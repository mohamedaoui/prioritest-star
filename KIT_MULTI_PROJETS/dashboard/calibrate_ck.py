"""Calibrate CK (source code) against the PROMISE / ckjm metrics (bytecode), on Apache Ant 1.6 (training side).

Each Ant 1.6 source file is analysed ALONE with CK, exactly as the dashboard analyses a pasted class. Its raw values
are compared with the PROMISE values of the same class, and a mapping is fitted per metric. Ant 1.7 is the test
release of the dashboard's model: it is NOT used for the fit, only to measure the end-to-end effect afterwards
(same model, same 1.7 classes, PROMISE metrics vs CK metrics converted with the 1.6 mapping).
    counts  : log1p(promise) = a + b * log1p(raw)      ratios : promise = a + b * raw
No bug label is used. Also saved: the medians used for the project-dependent metrics, and how well the model scores
on CK-derived metrics compared with the original PROMISE metrics of the same classes.

Usage: python dashboard/calibrate_ck.py --repo D:/dev/data/ant-git
"""
import argparse, io, json, subprocess, sys, tarfile, tempfile, warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import joblib, numpy as np, pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score, accuracy_score

HERE = Path(__file__).resolve().parent; KIT = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(KIT / 'classic_ml'))
from ck_bridge import FEATURES, PROJECT_DEPENDENT, run_ck, parse_source, raw_metrics, calibrate  # noqa: E402

LOG = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'loc', 'moa', 'amc', 'max_cc', 'avg_cc']
LINEAR = ['lcom3', 'dam', 'cam']


def one_file(args):
    rel, code, tmp = args
    d = Path(tempfile.mkdtemp(dir=tmp)); (d / 'src').mkdir()
    (d / 'src' / Path(rel).name).write_text(code, encoding='utf-8')
    try:
        info_all = parse_source(code)
        cls, meth = run_ck(d / 'src', d / 'out')
    except Exception:
        return []
    out = []
    for _, c in cls.iterrows():
        if c['class'] in info_all:
            out.append((c['class'], raw_metrics(c, meth[meth['class'] == c['class']], info_all[c['class']])))
    return out


def ck_of_release(repo, tag, version, workers):
    """Run CK on each source file of an Ant release alone; returns (raw CK metrics, PROMISE rows) for matched classes."""
    promise = pd.read_csv(KIT / 'data_csv' / 'ant' / f'ant-{version}.csv').drop_duplicates('name').set_index('name')
    tar = subprocess.run(['git', '-C', repo, 'archive', tag, 'src/main'], capture_output=True, check=True).stdout
    files = []
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        for m in t.getmembers():
            if m.name.endswith('.java'):
                key = m.name.split('src/main/', 1)[1][:-5].replace('/', '.')
                if key in promise.index:
                    files.append((m.name, t.extractfile(m).read().decode('latin-1')))
    print(f'{len(files)} source files of Ant {version} match a PROMISE class; running CK on each file alone...', flush=True)
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(workers) as ex:
        res = [r for rs in ex.map(one_file, [(n, c, tmp) for n, c in files]) for r in rs]
    raw = pd.DataFrame({k: v for k, v in res}).T.astype(float)
    raw = raw[raw.index.isin(promise.index)]
    print(f'{len(raw)} classes analysed', flush=True)
    return raw, promise


def main():
    warnings.filterwarnings('ignore')
    ap = argparse.ArgumentParser(); ap.add_argument('--repo', required=True); ap.add_argument('--tag', default='ANT_160')
    ap.add_argument('--version', default='1.6'); ap.add_argument('--eval-tag', default='ANT_170')
    ap.add_argument('--eval-version', default='1.7'); ap.add_argument('--workers', type=int, default=10)
    a = ap.parse_args()
    raw, promise = ck_of_release(a.repo, a.tag, a.version, a.workers)
    P = promise.loc[raw.index, FEATURES].astype(float)

    calib = {'fitted_on': f'Apache Ant {a.version} ({a.tag}), {len(raw)} classes, each file analysed alone with CK',
             'map': {}, 'quality': {}}
    for f in FEATURES:
        x, y = raw[f].values, P[f].values; ok = ~np.isnan(x)
        rho = spearmanr(x[ok], y[ok]).correlation if ok.sum() > 10 and np.std(x[ok]) > 0 else float('nan')
        q = {'spearman_raw_vs_promise': None if np.isnan(rho) else round(float(rho), 3), 'n': int(ok.sum())}
        if f in PROJECT_DEPENDENT or ok.sum() < 30 or np.std(x[ok]) == 0:
            calib['quality'][f] = {**q, 'mapping': 'none (estimated or constant)'}; continue
        kind = 'log' if f in LOG else 'linear'
        X = np.log1p(np.clip(x[ok], 0, None)) if kind == 'log' else x[ok]
        Y = np.log1p(y[ok]) if kind == 'log' else y[ok]
        b, a0 = np.polyfit(X, Y, 1)
        pred = a0 + b * X
        r2 = 1 - np.sum((Y - pred) ** 2) / np.sum((Y - Y.mean()) ** 2)
        calib['map'][f] = {'kind': kind, 'a': float(a0), 'b': float(b),
                           'range': [float(promise[f].min()), float(promise[f].max())]}
        calib['quality'][f] = {**q, 'mapping': kind, 'r2_after_mapping': round(float(r2), 3)}
    train_versions = ['1.3', '1.4', '1.5', '1.6']                 # medians from the training releases only
    allp = pd.concat([pd.read_csv(KIT / 'data_csv' / 'ant' / f'ant-{v}.csv') for v in train_versions])
    calib['medians'] = {'all': {f: float(allp[f].median()) for f in FEATURES},
                        'with_parent': {f: float(allp.loc[allp['dit'] > 1, f].median()) for f in FEATURES}}

    # end-to-end on the TEST release: same model, same classes, PROMISE metrics vs CK metrics converted with the
    # mapping fitted above (single-file estimates included)
    perf = json.loads((HERE / 'assets' / 'model_performance.json').read_text(encoding='utf-8'))
    model = joblib.load(KIT / perf['model_file'])
    raw, promise = ck_of_release(a.repo, a.eval_tag, a.eval_version, a.workers)
    P = promise.loc[raw.index, FEATURES].astype(float)
    ck = pd.DataFrame([calibrate(r, calib) for r in raw.to_dict('records')], index=raw.index)
    for f in ['ca', 'noc']:
        ck[f] = calib['medians']['all'][f]
    for f in ['ic', 'cbm', 'mfa']:
        ck[f] = ck[f].fillna(calib['medians']['with_parent'][f])
    y = (promise.loc[raw.index, 'bug'] > 0).astype(int).values
    sp = model['estimator'].predict_proba(P[FEATURES].values)[:, 1]
    sc = model['estimator'].predict_proba(ck[FEATURES].values)[:, 1]
    t = model['threshold']
    calib['end_to_end'] = {
        'note': f'Ant {a.eval_version} classes (test release, not used for the mapping nor for the model)',
        'mapping_fitted_on': a.version, 'model': perf['model_file'],
        'promise_metrics': {'auc': round(roc_auc_score(y, sp), 4), 'accuracy': round(accuracy_score(y, sp >= t), 4)},
        'ck_metrics': {'auc': round(roc_auc_score(y, sc), 4), 'accuracy': round(accuracy_score(y, sc >= t), 4)},
        'spearman_scores': round(float(spearmanr(sp, sc).correlation), 3), 'n': int(len(y))}
    out = HERE / 'assets' / 'ck_calibration.json'; out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(calib, indent=2, ensure_ascii=False), encoding='utf-8')
    print(pd.DataFrame(calib['quality']).T.to_string())
    print(json.dumps(calib['end_to_end'], indent=1)); print('->', out)


if __name__ == '__main__':
    main()

"""TCN features for the classic "bug or not" classifier (Ant), compared with the same search budget without them.

The TCN is the temporal branch of STAR (src/model.py): causal Conv1D, kernel 2, dilations 1 and 2, on the 20 metrics of
the class over its last 3 releases (v-2, v-1, v) plus their causal changes (delta), then a linear projection to a
32-number summary zT and a linear risk head. Missing past releases (new classes) are filled with the oldest known
release and flagged in a presence channel.

How it becomes ONE feature, "tcn_score", without leaking labels:
  * random split (same 80/20 rows as train_classic.py): on the train part, tcn_score is OUT-OF-FOLD (5 folds: TCNs
    trained on 4/5, scored on the remaining 1/5); on the test part it comes from TCNs trained on the whole train part.
    The classifier therefore never sees a score computed from its own label (classic stacking).
  * temporal split: the same thing with releases 1.3-1.6 as train and 1.7 as test.
  * each TCN = mean of 5 seeds; its epochs / weight decay are chosen on the train part only (out-of-fold AUC).
Inputs of the TCN are metrics only (never labels), and only releases <= v for a row of release v.

Then, for feature sets  history, history+tcn, process, process+tcn  (process = history + git, see train_classic.py),
the same Optuna search (LR / XGBoost / LightGBM x none / class weights, 10-fold CV on the train part, threshold chosen
on out-of-fold scores) is run, the best CV candidate of each set is refit and evaluated ONCE on the test part.

Usage: python classic_ml/tcn_features.py --project ant --time-limit-min 40
Outputs: results/classic_ml_tcn/<project>/ (final_metrics.json, trials.csv, model_<set>.joblib, tcn_<split>.pt)
"""
import argparse, json, sys, time, warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import train_classic as tc  # noqa: E402
from train_classic import (FEATURES, OUT_NAMES, SEED, add_history, add_process, best_of, build, cols, dedup,  # noqa
                           describe, load_project, metrics, best_threshold, search, test_once)

KIT = HERE.parent
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
LAGS = [2, 1, 0]                       # v-2, v-1, v (causal: never a later release)


# ----------------------------------------------------------------------------------------------- TCN (STAR branch)
class TCN(nn.Module):
    def __init__(self, f, d=32, dropout=0.1):
        super().__init__()
        self.tcn1 = nn.Conv1d(2 * f, d, 2, padding=1)            # same layers as CrossViewSTAR (use_delta=True)
        self.tcn2 = nn.Conv1d(d, d, 2, padding=2, dilation=2)
        self.proj = nn.Linear(d, d)
        self.drop = nn.Dropout(dropout)
        self.head = nn.Linear(d, 1)

    def embed(self, x):                                           # x [N, T, F] -> zT [N, d]
        T = x.shape[1]
        delta = torch.cat([torch.zeros_like(x[:, :1]), x[:, 1:] - x[:, :-1]], dim=1)
        t = torch.cat([x, delta], dim=2).transpose(1, 2)
        t = F.relu(self.tcn1(t))[:, :, :T]
        t = F.relu(self.tcn2(t))[:, :, :T]
        return self.proj(t[:, :, -1])

    def forward(self, x):
        return self.head(self.drop(self.embed(x))).squeeze(1)


def sequences(raw, d):
    """[N, 3, 21] array: log1p of the 20 metrics at v-2, v-1, v (+ presence flag); missing past = oldest known."""
    m = raw.drop_duplicates(['name', 'vidx']).set_index(['name', 'vidx'])[FEATURES]
    X = np.zeros((len(d), len(LAGS), len(FEATURES))); P = np.zeros((len(d), len(LAGS)))
    for t, lag in enumerate(LAGS):
        if lag == 0:
            X[:, t] = d[FEATURES].values; P[:, t] = 1
        else:
            X[:, t] = m.reindex(list(zip(d['name'], d['vidx'] - lag))).values
            P[:, t] = ~np.isnan(X[:, t]).any(1)
    for t in range(len(LAGS) - 2, -1, -1):                       # back-fill from the next (more recent) step
        miss = P[:, t] == 0
        X[miss, t] = X[miss, t + 1]
    X = np.log1p(np.clip(X, 0, None))
    return np.concatenate([X, P[..., None]], axis=2).astype(np.float32)


def fit_tcn(Xa, ya, p, seed):
    mu = Xa.reshape(-1, Xa.shape[2]).mean(0); sd = Xa.reshape(-1, Xa.shape[2]).std(0) + 1e-6
    mu[-1], sd[-1] = 0, 1                                         # presence flag left as 0/1
    torch.manual_seed(seed)
    net = TCN(Xa.shape[2], dropout=p['dropout']).to(DEV)
    opt = torch.optim.AdamW(net.parameters(), lr=p['lr'], weight_decay=p['wd'])
    x = torch.tensor((Xa - mu) / sd, device=DEV); y = torch.tensor(ya, dtype=torch.float32, device=DEV)
    pw = torch.tensor([(ya == 0).sum() / max(1, (ya == 1).sum())], device=DEV)
    for _ in range(p['epochs']):                                  # full batch: ~1.2k rows
        net.train(); opt.zero_grad()
        F.binary_cross_entropy_with_logits(net(x), y, pos_weight=pw).backward(); opt.step()
    net.eval()
    return {'net': net, 'mu': mu, 'sd': sd}


def predict_tcn(models, Xb):
    with torch.no_grad():
        return np.mean([torch.sigmoid(m['net'](torch.tensor((Xb - m['mu']) / m['sd'], device=DEV))).cpu().numpy()
                        for m in models], axis=0)


def fit_ensemble(Xa, ya, p, seeds=5):
    return [fit_tcn(Xa, ya, p, SEED + s) for s in range(seeds)]


def oof_scores(X, y, p, folds=5, seeds=5):
    oof = np.zeros(len(y))
    for a, b in StratifiedKFold(folds, shuffle=True, random_state=SEED).split(X, y):
        oof[b] = predict_tcn(fit_ensemble(X[a], y[a], p, seeds), X[b])
    return oof


def tune_tcn(X, y, log):
    """Small grid chosen on the train part only (out-of-fold AUC)."""
    best = None
    # full-batch training overfits fast on ~1.2k rows (300 epochs: OOF AUC 0.68 vs 0.76 at 20-100): short schedules
    for epochs, lr in ((20, 3e-3), (50, 3e-3), (100, 1e-3), (200, 1e-3)):
        for wd in (1e-2, 1e-1):
            p = {'epochs': epochs, 'wd': wd, 'lr': lr, 'dropout': 0.1}
            auc = roc_auc_score(y, oof_scores(X, y, p, seeds=3))
            log(f'  TCN grid {p}: OOF AUC {auc:.4f}')
            if best is None or auc > best[0]:
                best = (auc, p)
    return best[1]


def tcn_feature(Xtr_seq, ytr, Xte_seq, log, tag):
    t0 = time.time()
    p = tune_tcn(Xtr_seq, ytr, log)
    oof = oof_scores(Xtr_seq, ytr, p)
    models = fit_ensemble(Xtr_seq, ytr, p)
    te = predict_tcn(models, Xte_seq)
    thr = best_threshold(oof, ytr)
    info = {'params': p, 'oof_auc': round(float(roc_auc_score(ytr, oof)), 4),
            'oof_accuracy': round(float(metrics(ytr, oof, thr)['accuracy']), 4), 'threshold': thr,
            'seconds': round(time.time() - t0, 1)}
    log(f'[{tag}] TCN params {p}  OOF AUC {info["oof_auc"]}  ({info["seconds"]} s)')
    return oof, te, models, info


# ---------------------------------------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', default='ant')
    ap.add_argument('--data', default=str(KIT / 'data_csv'))
    ap.add_argument('--out', default=str(KIT / 'results' / 'classic_ml_tcn'))
    ap.add_argument('--time-limit-min', type=float, default=40)
    ap.add_argument('--trials', type=int, default=80)
    ap.add_argument('--temporal-trials', type=int, default=40)
    ap.add_argument('--models', nargs='+', default=['LR', 'XGB', 'LGBM'])
    ap.add_argument('--strategies', nargs='+', default=['none', 'weights'])
    ap.add_argument('--jobs', type=int, default=9)
    a = ap.parse_args()
    warnings.filterwarnings('ignore')
    out = Path(a.out) / a.project; out.mkdir(parents=True, exist_ok=True)
    logf = open(out / 'run.log', 'w', encoding='utf-8')

    def log(s):
        print(s, flush=True); logf.write(s + '\n'); logf.flush()

    t_start = time.time(); limit = a.time_limit_min * 60
    raw, versions = load_project(a.data, a.project)
    raw = add_process(add_history(raw), a.data, a.project)
    d = dedup(raw)
    seq = sequences(raw, d)
    sets = ['history', 'history+tcn', 'process', 'process+tcn']

    def columns(fs):
        return cols(fs.split('+')[0])

    def matrix(frame, fs, tcn):
        X = frame[columns(fs)].values.astype(float)
        return np.hstack([X, tcn[:, None]]) if fs.endswith('+tcn') else X

    report = {'project': a.project, 'device': DEV, 'tcn': 'STAR temporal branch: causal Conv1D k=2, dilations 1,2, '
              'inputs = 20 metrics x releases v-2..v + causal delta + presence flag, d=32',
              'feature_sets': sets, 'search': {'models': a.models, 'strategies': a.strategies, 'trials': a.trials}}

    # ---- random split (same rows as train_classic.py)
    idx_tr, idx_te = train_test_split(np.arange(len(d)), test_size=.2, stratify=d['y'], random_state=SEED)
    ytr, yte = d['y'].values[idx_tr], d['y'].values[idx_te]
    oof, te_score, models, info = tcn_feature(seq[idx_tr], ytr, seq[idx_te], log, 'random')
    info['test_alone'] = test_once_scores(te_score, yte, info['threshold'])
    log(f'[random] TCN alone on test: {info["test_alone"]}')
    report['tcn_random'] = info
    torch.save([{'state': m['net'].state_dict(), 'mu': m['mu'], 'sd': m['sd']} for m in models], out / 'tcn_random.pt')
    dtr, dte = d.loc[idx_tr], d.loc[idx_te]
    Xtr = {fs: matrix(dtr, fs, oof) for fs in sets}

    budget = limit * 0.6 - (time.time() - t_start)
    jobs = [(fs, m, s, Xtr[fs], ytr) for fs in sets for m in a.models for s in a.strategies]
    log(f'search: {len(jobs)} studies x <= {a.trials} trials, {budget / 60:.1f} min')
    trials, _ = search(jobs, a.trials, budget, 2.0, out, 'random', a.jobs)
    summary = (trials.sort_values('cv_accuracy', ascending=False).groupby(['features', 'model', 'strategy']).head(1))
    log(summary[['features', 'model', 'strategy', 'cv_accuracy', 'cv_f1_bug', 'cv_auc']].to_string(index=False))
    report['best'], report['test_random_split'] = {}, {}
    for fs in sets:
        b, p = best_of(trials[trials.features == fs])
        est = build(b['model'], b['strategy'], p, ytr).fit(Xtr[fs], ytr)
        res = test_once(est, float(b['threshold']), matrix(dte, fs, te_score), yte, f'random 20 % test, {fs}')
        res['tcn_rank'] = tcn_rank(est, fs, matrix(dte, fs, te_score))
        report['best'][fs] = {'model': b['model'], 'strategy': b['strategy'], 'params': p,
                              'cv_accuracy': float(b['cv_accuracy']), 'cv_auc': float(b['cv_auc'])}
        report['test_random_split'][fs] = res
        joblib.dump({'estimator': est, 'threshold': float(b['threshold']),
                     'input_columns': columns(fs) + (['tcn_score'] if fs.endswith('+tcn') else []),
                     'feature_set': fs, 'model': b['model'], 'strategy': b['strategy'], 'params': p,
                     'tcn_weights': 'tcn_random.pt' if fs.endswith('+tcn') else None},
                    out / f'model_{fs.replace("+", "_")}.joblib')
        log(f'TEST random [{fs}] {b["model"]}/{b["strategy"]}: acc {res["accuracy"]} F1 {res["f1_bug"]} '
            f'AUC {res["auc"]} {res["confusion_matrix"]}  tcn_rank={res["tcn_rank"]}')

    # ---- temporal split: older releases -> newest
    old, new = versions[:-1], versions[-1]
    mo, mn = d['version'].isin(old).values, (d['version'] == new).values
    do_, dn = d[mo], d[mn]; yo, yn = do_['y'].values, dn['y'].values
    oof_o, te_n, models_t, info_t = tcn_feature(seq[mo], yo, seq[mn], log, 'temporal')
    info_t['test_alone'] = test_once_scores(te_n, yn, info_t['threshold'])
    log(f'[temporal] TCN alone on {new}: {info_t["test_alone"]}')
    report['tcn_temporal'] = info_t
    torch.save([{'state': m['net'].state_dict(), 'mu': m['mu'], 'sd': m['sd']} for m in models_t], out / 'tcn_temporal.pt')
    remaining = max(300., limit - (time.time() - t_start) - 60)
    tjobs = []
    for fs in sets:                     # best family of the random search, re-tuned on the older releases only
        b, _ = best_of(trials[trials.features == fs])
        tjobs.append((fs, b['model'], b['strategy'], matrix(do_, fs, oof_o), yo))
    ttrials, _ = search(tjobs, a.temporal_trials, remaining, 2.0, out, 'temporal', len(tjobs))
    report['temporal'] = {'train_releases': old, 'test_release': new, 'results': {}}
    for fs in sets:
        b, p = best_of(ttrials[ttrials.features == fs])
        est = build(b['model'], b['strategy'], p, yo).fit(matrix(do_, fs, oof_o), yo)
        res = test_once(est, float(b['threshold']), matrix(dn, fs, te_n), yn, f'release {new}, {fs}')
        report['temporal']['results'][fs] = {'model': b['model'], 'strategy': b['strategy'], 'params': p, 'test': res}
        joblib.dump({'estimator': est, 'threshold': float(b['threshold']),
                     'input_columns': columns(fs) + (['tcn_score'] if fs.endswith('+tcn') else []),
                     'feature_set': fs, 'model': b['model'], 'strategy': b['strategy'], 'params': p, 'trained_on': old,
                     'tcn_weights': 'tcn_temporal.pt' if fs.endswith('+tcn') else None},
                    out / f'model_temporal_{fs.replace("+", "_")}.joblib')
        log(f'TEST temporal [{fs}] {b["model"]}/{b["strategy"]}: acc {res["accuracy"]} F1 {res["f1_bug"]} '
            f'AUC {res["auc"]} {res["confusion_matrix"]}')

    pd.concat([trials, ttrials], ignore_index=True).to_csv(out / 'trials.csv', index=False)
    report['total_seconds'] = round(time.time() - t_start, 1)
    (out / 'final_metrics.json').write_text(json.dumps(report, indent=2, default=str), encoding='utf-8')
    log(f'done in {report["total_seconds"] / 60:.1f} min -> {out}')


def test_once_scores(s, y, thr):
    m = metrics(y, s, thr)
    return {k: round(float(v), 4) for k, v in m.items()}


def tcn_rank(est, fs, X):
    """Rank of tcn_score among the inputs (mean |SHAP| for trees, |coef| for LR); None without the TCN feature."""
    if not fs.endswith('+tcn'):
        return None
    clf = est.named_steps['clf']
    Z = est.named_steps['scale'].transform(est.named_steps['prepare'].transform(X))
    if hasattr(clf, 'coef_'):
        imp = np.abs(clf.coef_[0])
    else:
        import shap
        sv = shap.TreeExplainer(clf).shap_values(Z)
        sv = sv[1] if isinstance(sv, list) else sv
        imp = np.abs(sv[..., 1] if sv.ndim == 3 else sv).mean(0)
    names = OUT_NAMES[fs.split('+')[0]] + ['tcn_score']
    order = [names[k] for k in np.argsort(-imp)]
    return {'rank': order.index('tcn_score') + 1, 'of': len(names), 'top5': order[:5]}


if __name__ == '__main__':
    main()

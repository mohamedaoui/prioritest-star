"""Temporal test with a decision rule chosen by forward-chaining validation on the OLDER releases only.

train_classic.py picks the temporal threshold on random CV folds of releases 1.3-1.6, which mixes releases. Here the
same tuned model (hyperparameters from final_metrics.json, chosen on 1.3-1.6) is validated "forward":
    train 1.3-1.4 -> predict 1.5,   train 1.3-1.5 -> predict 1.6
and three decision rules are compared on those predictions (mean accuracy over the validation releases):
    cv_threshold   : the probability threshold of train_classic.py (unchanged reference)
    fwd_threshold  : the probability threshold that maximises accuracy on the forward predictions
    flag_rate      : flag the top r % of classes of the release (r maximising forward accuracy)
The winning rule is then applied ONCE to release 1.7 with the model refit on 1.3-1.6 (the saved temporal model).

Usage: python classic_ml/temporal_threshold.py --run results/classic_ml/ant --run results/classic_ml_process/ant
"""
import argparse, json, sys, warnings
from pathlib import Path
import joblib, numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_classic import (load_project, add_history, add_process, dedup, cols, build, score, best_threshold,  # noqa
                           test_once, KIT)

RATES = np.round(np.arange(0.05, 0.505, 0.01), 2)


def rate_rule(s, r):
    """Threshold flagging the top r fraction of the scores s."""
    k = max(1, int(round(r * len(s))))
    return float(np.sort(s)[::-1][k - 1]) - 1e-12


def main():
    warnings.filterwarnings('ignore')
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', action='append', required=True, help='result folder of train_classic.py (repeatable)')
    ap.add_argument('--project', default='ant'); ap.add_argument('--data', default=str(KIT / 'data_csv'))
    a = ap.parse_args()
    raw, versions = load_project(a.data, a.project)
    raw = add_history(raw)
    if (Path(a.data) / 'process' / f'{a.project}.csv').exists():
        raw = add_process(raw, a.data, a.project)
    old, new = versions[:-1], versions[-1]
    dnew = dedup(raw[raw.version == new]); yn = dnew['y'].values
    summary = {}
    for run in a.run:
        run = Path(run); rep = json.loads((run / 'final_metrics.json').read_text(encoding='utf-8'))
        for fs, r in rep['temporal']['results'].items():
            m, s, p, cv_thr = r['model'], r['strategy'], r['params'], r['test']['threshold']
            # forward-chaining validation on the older releases only
            val = []
            for k in range(2, len(old)):
                dtr, dva = dedup(raw[raw.version.isin(old[:k])]), dedup(raw[raw.version == old[k]])
                est = build(m, s, p, dtr['y'].values).fit(dtr[cols(fs)].values.astype(float), dtr['y'].values)
                val.append((old[k], score(est, dva[cols(fs)].values.astype(float)), dva['y'].values))
            acc = lambda thr_of: float(np.mean([np.mean((sc >= thr_of(sc)) == y) for _, sc, y in val]))  # noqa
            pooled_s, pooled_y = np.concatenate([v[1] for v in val]), np.concatenate([v[2] for v in val])
            fwd_thr = best_threshold(pooled_s, pooled_y)
            rate_acc = {float(q): acc(lambda sc, q=q: rate_rule(sc, q)) for q in RATES}
            best_rate = max(rate_acc, key=rate_acc.get)
            rules = {'cv_threshold': acc(lambda sc: cv_thr), 'fwd_threshold': acc(lambda sc: fwd_thr),
                     'flag_rate': rate_acc[best_rate]}
            choice = max(rules, key=rules.get)
            # single test on the newest release with the saved temporal model (fit on all older releases)
            saved = joblib.load(run / f'model_temporal_{fs}.joblib'); est = saved['estimator']
            Xn = dnew[cols(fs)].values.astype(float); sn = score(est, Xn)
            thr = {'cv_threshold': cv_thr, 'fwd_threshold': fwd_thr, 'flag_rate': rate_rule(sn, best_rate)}[choice]
            res = test_once(est, thr, Xn, yn, f'release {new} (trained on {", ".join(old)}), {fs} features, rule {choice}')
            out = {'model': f'{m}/{s}', 'validation_releases': [v[0] for v in val],
                   'forward_validation_accuracy': {k: round(v, 4) for k, v in rules.items()},
                   'flag_rate': best_rate, 'fwd_threshold': round(fwd_thr, 4), 'cv_threshold': cv_thr,
                   'chosen_rule': choice, 'test': res}
            summary[f'{run.parent.name}/{fs}'] = out
            joblib.dump({**saved, 'threshold': float(thr), 'decision_rule': choice, 'flag_rate': best_rate},
                        run / f'model_temporal_{fs}_fwd.joblib')
            print(f'[{run.parent.name}/{fs}] {m}/{s} forward val acc {out["forward_validation_accuracy"]} -> {choice} '
                  f'(rate {best_rate}) | TEST {new}: acc={res["accuracy"]} f1={res["f1_bug"]} auc={res["auc"]} '
                  f'P={res["precision_bug"]} R={res["recall_bug"]} CM={res["confusion_matrix"]} base={res["baseline_always_clean"]}',
                  flush=True)
            (run / 'temporal_forward.json').write_text(json.dumps(
                {k: v for k, v in summary.items() if k.startswith(run.parent.name)}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()

"""Pre-compute everything the dashboard shows about the model, so the dashboard itself never trains or re-splits.

Uses the TEMPORAL model of classic_ml/train_classic.py (trained on Ant 1.3–1.6, threshold chosen by cross-validation
on those releases, tested once on 1.7, each part deduplicated as in the training script), checks that it reproduces
the saved test metrics, then stores in dashboard/assets/model_performance.json:
  KPIs + baseline, confusion matrix, ROC curve, global importance (mean |SHAP| on the test set, top 10),
  the linear-model terms needed for exact per-class SHAP values, and the dataset means / medians of each metric.

Usage: python dashboard/prepare_dashboard.py
"""
import json, sys, warnings
from pathlib import Path
import joblib, numpy as np, pandas as pd
from sklearn.metrics import roc_curve, roc_auc_score, confusion_matrix, accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

HERE = Path(__file__).resolve().parent; KIT = HERE.parent
sys.path.insert(0, str(KIT / 'classic_ml'))
from train_classic import load_project, add_history, dedup, FEATURES, SEED  # noqa: E402

MODEL = KIT / 'results' / 'classic_ml' / 'ant' / 'model_temporal_base.joblib'


def main():
    warnings.filterwarnings('ignore')
    m = joblib.load(MODEL); est, thr = m['estimator'], float(m['threshold'])
    saved = json.loads((MODEL.parent / 'final_metrics.json').read_text(encoding='utf-8'))['temporal']['results']['base']['test']
    raw, versions = load_project(KIT / 'data_csv', 'ant'); raw = add_history(raw)
    old, new = versions[:-1], versions[-1]
    dold, dnew = dedup(raw[raw.version.isin(old)]), dedup(raw[raw.version == new])
    Xtr, Xte = dold[FEATURES].values.astype(float), dnew[FEATURES].values.astype(float)
    yte = dnew['y'].values; d = dold
    s = est.predict_proba(Xte)[:, 1]; pred = (s >= thr).astype(int)
    kpi = {'accuracy': accuracy_score(yte, pred), 'f1_bug': f1_score(yte, pred), 'precision_bug': precision_score(yte, pred),
           'recall_bug': recall_score(yte, pred), 'auc': roc_auc_score(yte, s), 'baseline_always_clean': 1 - yte.mean()}
    for k in ['accuracy', 'f1_bug', 'auc']:            # the split and the model must reproduce the saved test result
        assert abs(kpi[k] - saved[k]) < 1e-3, (k, kpi[k], saved[k])
    tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
    fpr, tpr, _ = roc_curve(yte, s)

    # exact SHAP values of a linear model with an independent (training) background: coef * (z - mean_background(z))
    pre, sc, clf = est.named_steps['prepare'], est.named_steps['scale'], est.named_steps['clf']
    z_tr, z_te = sc.transform(pre.transform(Xtr)), sc.transform(pre.transform(Xte))
    coef, zbar = clf.coef_[0], z_tr.mean(0)
    sv = coef * (z_te - zbar)
    import shap                                         # cross-check with the shap library
    ref = shap.LinearExplainer(clf, shap.maskers.Independent(z_tr, max_samples=len(z_tr))).shap_values(z_te)
    assert np.allclose(sv, ref, atol=1e-6)
    imp = np.abs(sv).mean(0); order = np.argsort(-imp)[:10]

    allx = d[FEATURES]
    out = {
        'model_file': str(MODEL.relative_to(KIT)).replace('\\', '/'),
        'model': {'name': 'Régression logistique (%s, C = %.3g)' % (clf.penalty.upper(), clf.C), 'features': '20 métriques CK (log1p + standardisation)',
                  'threshold': thr, 'trained_on': f'Apache Ant {old[0]}–{old[-1]} ({len(Xtr)} classes)',
                  'test_on': f'Apache Ant {new} ({len(Xte)} classes, évalué une seule fois)'},
        'kpi': {k: round(float(v), 4) for k, v in kpi.items()},
        'confusion_matrix': {'TN': int(tn), 'FP': int(fp), 'FN': int(fn), 'TP': int(tp)},
        'roc': {'fpr': [round(float(x), 4) for x in fpr], 'tpr': [round(float(x), 4) for x in tpr]},
        'global_importance': [{'feature': FEATURES[k], 'mean_abs_shap': round(float(imp[k]), 4),
                               'direction': 'augmente le risque' if coef[k] > 0 else 'diminue le risque'} for k in order],
        'shap_linear': {'coef': coef.tolist(), 'background_mean_z': zbar.tolist(), 'intercept': float(clf.intercept_[0]),
                        'note': 'SHAP exacts pour un modèle linéaire, vérifiés avec shap.LinearExplainer'},
        'dataset': {'mean': {f: round(float(allx[f].mean()), 3) for f in FEATURES},
                    'median': {f: round(float(allx[f].median()), 3) for f in FEATURES}, 'n': int(len(d))},
    }
    p = HERE / 'assets' / 'model_performance.json'; p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps(out['kpi']), out['confusion_matrix'], [g['feature'] for g in out['global_importance']], '->', p)


if __name__ == '__main__':
    main()

"""Étape 2 : Rhazi reproduit comparé aux modèles existants, sur les MÊMES classes de test.

Lit results/rhazi/<projet>_<entrées>/test_scores.npz et les scores déjà enregistrés des autres modèles
(results/phase1/ant/test_scores.npz, results/retune/<projet>_test_scores.npz), vérifie que les classes sont identiques
et dans le même ordre, puis calcule pour chaque modèle les métriques de la fiche et les écarts APPARIÉS
(bootstrap sur les classes, 2000 tirages) contre Rhazi. Tous les scores : probabilité moyenne des 10 graines.

Usage : python compare_rhazi.py --project ant   ->  results/rhazi/<projet>_comparaison.json + RHAZI_RESULTS_<PROJET>.md
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
import stats as S  # noqa: E402

BASE = {'ant': 'results/phase1/ant/test_scores.npz', 'camel': 'results/retune/camel_test_scores.npz',
        'poi': 'results/retune/poi_test_scores.npz'}
LABEL = {'B_LR': 'Régression logistique', 'B_RF': 'Random Forest', 'B_ET': 'ExtraTrees', 'B_kNN_cosine': 'Vote kNN cosinus (règle seule)',
         'A2_TCN_BCE': 'STAR A2 (TCN)', 'A5_plus_InfoNCE': 'STAR A5 (recommandé)', 'STAR_R_blend': 'Mélange STAR + LR + ET'}
PAIR = ['AP', 'R@20LOC_density', 'Popt_density']


def row(p, y, loc, thr=0.5):
    d = p / np.maximum(loc, 1); pred = (p > thr).astype(int)
    return {'AP': S.metric_fn('AP')(p, y, loc), 'Popt_density': S.metric_fn('Popt_density')(p, y, loc),
            **{f'R@{b}LOC_density': S.recall_at_loc(d, y, loc, b / 100) for b in (10, 20, 30)},
            'F1_defective': f1_score(y, pred, zero_division=0), 'F1_weighted': f1_score(y, pred, average='weighted', zero_division=0),
            'accuracy': accuracy_score(y, pred)}


def f(x, s=False):
    return (f'{x:+.3f}' if s else f'{x:.3f}').replace('.', ',')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--project', default='ant'); ap.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args()
    b = np.load(ROOT / BASE[a.project]); y, loc, ids = b['y'].astype(int), b['loc'].astype(float), b['ids']
    models = {LABEL[k]: b[f'prob_{k}'] for k in LABEL if f'prob_{k}' in b.files}
    for feat, name in [('static', 'Rhazi (20 métriques)'), ('static_delta', 'Rhazi (20 métriques + variations)')]:
        p = ROOT / 'results' / 'rhazi' / f'{a.project}_{feat}' / 'test_scores.npz'
        if p.exists():
            r = np.load(p)
            assert (r['ids'] == ids).all() and (r['y'] == y).all(), 'classes de test différentes'
            models[name] = r['prob_Rhazi']
    ref = 'Rhazi (20 métriques)'
    rows = {m: row(p, y, loc) for m, p in models.items()}
    pairs = {}
    for m, p in models.items():
        if m == ref:
            continue
        pairs[m] = {}
        for k in PAIR:
            dlt, lo, hi, pv = S.paired_bootstrap(p, models[ref], y, loc, metric=k, n=a.boot)
            pairs[m][k] = {'diff': round(dlt, 4), 'CI95': [round(lo, 4), round(hi, 4)], 'p': round(pv, 3)}
    (ROOT / 'results' / 'rhazi' / f'{a.project}_comparaison.json').write_text(
        json.dumps({'n': int(len(y)), 'defective': int(y.sum()), 'models': rows, 'vs_Rhazi_static': pairs}, indent=1, ensure_ascii=False))
    md = [f'# Étape 2 — Rhazi et al. reproduit sur {a.project} ({len(y)} classes de test, {int(y.sum())} défectueuses)', '',
          'Mêmes classes, même partition chronologique, même budget de réglage sur la validation. Scores : probabilité moyenne de 10 '
          'graines. Seuil de décision 0,5 (pour Rhazi, c\'est exactement son vote pondéré). Généré par `python compare_rhazi.py --project '
          f'{a.project}`.', '',
          '| Modèle | AP | Rappel@10 % LOC | Rappel@20 % LOC | Rappel@30 % LOC | Popt | F1 défectueuses | F1 pondéré | Accuracy |',
          '|---|---|---|---|---|---|---|---|---|']
    for m, r in rows.items():
        md.append(f"| {m} | {f(r['AP'])} | {f(r['R@10LOC_density'])} | {f(r['R@20LOC_density'])} | {f(r['R@30LOC_density'])} | "
                  f"{f(r['Popt_density'])} | {f(r['F1_defective'])} | {f(r['F1_weighted'])} | {f(r['accuracy'])} |")
    md += ['', f'**Écarts appariés contre {ref}** (bootstrap sur les classes) :', '', '| Modèle | ΔAP | ΔRappel@20 % LOC | ΔPopt |', '|---|---|---|---|']
    for m, pr in pairs.items():
        md.append('| ' + m + ' | ' + ' | '.join(f"{f(pr[k]['diff'], True)} [{f(pr[k]['CI95'][0], True)} ; {f(pr[k]['CI95'][1], True)}], p = {f(pr[k]['p'])}" for k in PAIR) + ' |')
    (ROOT / f'RHAZI_RESULTS_{a.project.upper()}.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    print('\n'.join(md))


if __name__ == '__main__':
    main()

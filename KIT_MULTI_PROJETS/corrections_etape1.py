"""Étape 1 de la fiche de remarques : tableaux cohérents recalculés à partir des scores de test sauvegardés.

Aucun modèle n'est réentraîné : on relit les scores de l'ensemble de 10 graines déjà enregistrés
(results/phase1/ant/test_scores.npz et results/retune/camel_test_scores.npz) et on recalcule, sur UNE base unique
(la probabilité moyenne des 10 graines, clés prob_*, car s_i = p_i / LOC_i exige une probabilité et non un rang) :
  * les métriques de chaque modèle (AP, rappel des classes défectueuses à 10/20/30 % des LOC, Popt) ;
  * les écarts APPARIÉS (bootstrap sur les classes, 2000 tirages) contre la régression logistique
    et entre étapes successives de l'ablation (A2 -> A3 -> A4 -> A5 -> A6).
Les métriques d'effort classent toutes par densité s_i = p_i / max(1, LOC_i), règle commune à tous les modèles.

Usage : python corrections_etape1.py   ->  results/corrections_etape1/{ant,camel}.json + CORRECTIONS_ETAPE1_TABLES.md
"""
import json
from pathlib import Path

import numpy as np

from src.stats import metric_fn, paired_bootstrap, recall_at_loc

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results' / 'corrections_etape1'
SOURCES = {'ant': ('results/phase1/ant/test_scores.npz', 'Ant 1.7 (fenêtre stricte)'),
           'camel': ('results/retune/camel_test_scores.npz', 'Camel 1.6 (réglage interne à 1.4)')}
MODELS = ['A1_HGB', 'A2_TCN_BCE', 'A3_graph_classic_fusion_BCE', 'A4_similarity_fusion_BCE', 'A5_plus_InfoNCE',
          'A6_STAR_full', 'A7_STAR_plus', 'B_LR', 'B_RF', 'B_ET', 'B_kNN_cosine', 'STAR_R_blend']
LABEL = {'A1_HGB': 'A1 Boosting', 'A7_STAR_plus': 'A7 STAR+', 'B_kNN_cosine': 'k plus proches voisins (cos.)', 'A2_TCN_BCE': 'A2 TCN + BCE', 'A3_graph_classic_fusion_BCE': 'A3 + graphe',
         'A4_similarity_fusion_BCE': 'A4 + fusion cosinus', 'A5_plus_InfoNCE': 'A5 + InfoNCE',
         'A6_STAR_full': 'A6 + RankNet', 'B_LR': 'Régression logistique', 'B_RF': 'Random Forest',
         'B_ET': 'ExtraTrees', 'STAR_R_blend': 'Mélange STAR + LR + ET'}
STEPS = [('A2_TCN_BCE', 'A1_HGB'), ('A3_graph_classic_fusion_BCE', 'A2_TCN_BCE'), ('A4_similarity_fusion_BCE', 'A3_graph_classic_fusion_BCE'),
         ('A5_plus_InfoNCE', 'A4_similarity_fusion_BCE'), ('A6_STAR_full', 'A5_plus_InfoNCE')]
PAIR_METRICS = ['AP', 'R@20LOC_density', 'Popt_density']


def dens(s, loc):
    return np.asarray(s, float) / np.maximum(np.asarray(loc, float), 1)


def model_row(s, y, loc):
    d = dens(s, loc)
    return {'AP': metric_fn('AP')(s, y, loc), 'Popt_density': metric_fn('Popt_density')(s, y, loc),
            **{f'R@{b}LOC_density': recall_at_loc(d, y, loc, b / 100) for b in (10, 20, 30)}}


def pair(a, b, y, loc):
    out = {}
    for m in PAIR_METRICS:
        diff, lo, hi, p = paired_bootstrap(a, b, y, loc, metric=m)
        out[m] = {'diff': round(diff, 4), 'CI95': [round(lo, 4), round(hi, 4)], 'p': round(p, 3)}
    return out


def fmt(x):
    return f'{x:.3f}'.replace('.', ',')


def fmt_pair(r):
    return f"{r['diff']:+.3f} [{r['CI95'][0]:+.3f} ; {r['CI95'][1]:+.3f}], p = {r['p']:.3f}".replace('.', ',')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    md = ['# Étape 1 — tableaux recalculés (base unique : probabilité moyenne des 10 graines)', '',
          'Généré par `python corrections_etape1.py`. Effort : tri par densité p/LOC, sélection par préfixe '
          '(arrêt avant la première classe qui dépasse le budget). Écarts : bootstrap apparié sur les classes, 2000 tirages.', '']
    for proj, (path, title) in SOURCES.items():
        z = np.load(HERE / path)
        y, loc = z['y'].astype(int), z['loc'].astype(float)
        models = [m for m in MODELS if f'prob_{m}' in z.files]
        P = {m: z[f'prob_{m}'] for m in models}   # probabilité moyenne des 10 graines (et non le rang moyen)
        rows = {m: model_row(P[m], y, loc) for m in models}
        vs_lr = {m: pair(P[m], P['B_LR'], y, loc) for m in models if m != 'B_LR'}
        steps = {f'{a}_vs_{b}': pair(P[a], P[b], y, loc) for a, b in STEPS}
        res = {'project': proj, 'n': int(len(y)), 'defective': int(y.sum()),
               'majority_share': round(1 - y.mean(), 4), 'models': rows, 'vs_LR': vs_lr, 'steps': steps}
        (OUT / f'{proj}.json').write_text(json.dumps(res, indent=1, ensure_ascii=False))

        md += [f'## {title} — {len(y)} classes, {int(y.sum())} défectueuses '
               f'(classe majoritaire {fmt(1 - y.mean())})', '',
               '| Modèle | AP | Rappel@10 % LOC | Rappel@20 % LOC | Rappel@30 % LOC | Popt |', '|---|---|---|---|---|---|']
        for m in models:
            r = rows[m]
            md.append(f"| {LABEL[m]} | {fmt(r['AP'])} | {fmt(r['R@10LOC_density'])} | {fmt(r['R@20LOC_density'])} "
                      f"| {fmt(r['R@30LOC_density'])} | {fmt(r['Popt_density'])} |")
        md += ['', '**Écarts appariés contre la régression logistique**', '',
               '| Modèle | ΔAP | ΔRappel@20 % LOC | ΔPopt |', '|---|---|---|---|']
        for m, r in vs_lr.items():
            md.append(f"| {LABEL[m]} | {fmt_pair(r['AP'])} | {fmt_pair(r['R@20LOC_density'])} | {fmt_pair(r['Popt_density'])} |")
        md += ['', '**Écarts appariés entre étapes successives de l\'ablation**', '',
               '| Étape | ΔAP | ΔRappel@20 % LOC | ΔPopt |', '|---|---|---|---|']
        for (a, b) in STEPS:
            r = steps[f'{a}_vs_{b}']
            md.append(f"| {LABEL[b]} → {LABEL[a]} | {fmt_pair(r['AP'])} | {fmt_pair(r['R@20LOC_density'])} "
                      f"| {fmt_pair(r['Popt_density'])} |")
        md.append('')
        print(proj, 'ok')
    (HERE / 'CORRECTIONS_ETAPE1_TABLES.md').write_text('\n'.join(md) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

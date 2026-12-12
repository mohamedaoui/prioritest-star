"""Étape 3 (fiche) : TabPFN comme modèle de comparaison, sur la population complète et les mêmes entrées.

TabPFN (Hollmann et al., 2025) est un modèle pré-entraîné pour les petits tableaux : il prédit sans réglage
d'hyperparamètres. On le compare aux arbres et à la régression logistique déjà évalués par git_ablation_full.py,
sur les MÊMES classes de test et avec les MÊMES entrées :
  C1 (20 métriques) et la meilleure configuration Git du projet (Ant : C4 ; Camel : C3).
Entraînement sur toutes les versions avant le test (Ant 1.3–1.6, Camel 1.0–1.4), comme les références réentraînées.

Prérequis : pip install tabpfn ; les poids sont téléchargés depuis huggingface.co au premier lancement (accès réseau
nécessaire). Sur CPU, compter quelques minutes par projet.
Usage : python tabpfn_compare.py --project ant  ->  results/tabpfn/<projet>.json + TABPFN_<PROJET>.md
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
import git_ablation_full as GA  # noqa: E402
from git_ablation import GIT_BASE  # noqa: E402
import stats as S  # noqa: E402

BEST = {'ant': 'C4', 'camel': 'C3'}


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=3)
    a = a.parse_args()
    from tabpfn import TabPFNClassifier
    GA.PROJECT = a.project; d = GA.table(); V = GA.VERS_OF[a.project]
    VAR = [f'd1_{f}' for f in GA.FEAT] + [f'd2_{f}' for f in GA.FEAT] + ['new_1', 'new_2']
    cfg = {'C1': [], 'C3': GIT_BASE, 'C4': VAR + GIT_BASE}
    fit, te = d.version.isin(V[:-1]), d.version == V[-1]
    ref = np.load(ROOT / 'results' / 'git_ablation' / f'{a.project}_full_test_scores.npz')
    y, loc = ref['y'], ref['loc']; assert (d.loc[te, 'y'].to_numpy() == y).all()
    P, rows, pairs = {}, {}, {}
    for c in ['C1', BEST[a.project]]:
        X = lambda r: d.loc[r, GA.FEAT + cfg[c]].to_numpy(float)
        P[f'{c}|TabPFN'] = np.mean([TabPFNClassifier(random_state=s).fit(X(fit), d.loc[fit, 'y']).predict_proba(X(te))[:, 1]
                                    for s in range(a.seeds)], 0)
        for m in ['LR', 'ET', 'RF']:
            P[f'{c}|{m}'] = ref[f'{c}__{m}']
    for k, p in P.items():
        rows[k] = {'AP': S.metric_fn('AP')(p, y, loc), 'R@20': S.recall_at_loc(p / np.maximum(loc, 1), y, loc, .2),
                   'Popt': S.metric_fn('Popt_density')(p, y, loc)}
    for c in ['C1', BEST[a.project]]:
        for m in ['LR', 'ET', 'RF']:
            pairs[f'{c}: TabPFN vs {m}'] = {k: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in
                                            S.paired_bootstrap(P[f'{c}|TabPFN'], P[f'{c}|{m}'], y, loc, k, n=2000)]))
                                            for k in ['AP', 'R@20LOC_density', 'Popt_density']}
    out = ROOT / 'results' / 'tabpfn'; out.mkdir(parents=True, exist_ok=True)
    (out / f'{a.project}.json').write_text(json.dumps({'test': rows, 'pairs': pairs}, indent=1))
    fr = lambda x, sg=False: (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    md = [f'# TabPFN comparé aux références ({a.project}, test {V[-1]})', '', '| Modèle | AP | R@20 % LOC | Popt |', '|---|---|---|---|']
    md += [f"| {k} | {fr(r['AP'])} | {fr(r['R@20'])} | {fr(r['Popt'])} |" for k, r in rows.items()]
    md += ['', '| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |', '|---|---|---|---|']
    md += [f'| {c} | ' + ' | '.join(f"{fr(v[k]['diff'], True)} ({fr(v[k]['p'])})" for k in ['AP', 'R@20LOC_density', 'Popt_density']) + ' |'
           for c, v in pairs.items()]
    (ROOT / f'TABPFN_{a.project.upper()}.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


if __name__ == '__main__':
    main()

"""Fiche §4.6 : « Rhazi, puis Rhazi enrichi par Git et le graphe » — le gain vient-il des nouvelles informations ?

Population complète (comme adaptive_fusion.py) : Ant 1.3–1.5 / 1.6 / 1.7, Camel 1.0–1.2 / 1.4 / 1.6.
  Rhazi statique : 20 métriques, D = 64 (tableau 5 de l'article) ;
  Rhazi enrichi  : les trois vues de l'étape 4 concaténées (statique + variations et Git + descripteurs du graphe,
                   97 variables). Avec D = 64, la couche d'attention aurait 97 x 64 = 6 208 dimensions : trop lourd sur
                   CPU ; D est ramené à 16 (écart documenté à l'article), le reste est inchangé.
Réglage de N et du nombre d'époques sur la version de validation (mêmes grilles que rhazi.py), réentraînement sur
toutes les versions avant le test, 10 graines.

Usage : python rhazi_full.py --project ant  ->  results/rhazi/<projet>_full.json + scores
"""
import argparse, json, sys, time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
import rhazi as R  # noqa: E402
import adaptive_fusion as AF  # noqa: E402
import stats as S  # noqa: E402


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=10)
    a = a.parse_args(); torch.set_num_threads(2); t0 = time.time()
    d, cols = AF.build(a.project); V = AF.GA.VERS_OF[a.project]
    tr, va, te, fit = d.version.isin(V[:-2]), d.version == V[-2], d.version == V[-1], d.version.isin(V[:-1])
    y = lambda r: d.loc[r, 'y'].to_numpy().astype(int); yte = y(te); loc = d.loc[te, 'loc_raw'].to_numpy()
    res, P = {}, {}
    for name, feats, D in [('Rhazi statique', cols['S'], 64), ('Rhazi enrichi', cols['S'] + cols['E'] + cols['G'], 16)]:
        R.PAPER['D'] = D; X = lambda r: d.loc[r, feats].to_numpy(float)
        grid = {}
        for s in [1, 2]:
            for k, (pv,) in R.train_and_score(X(tr), y(tr), [X(va)], R.N_GRID, R.EPOCH_GRID, s).items():
                grid.setdefault(k, []).append(S.metric_fn('AP')(pv, y(va), None))
        best = max(grid, key=lambda k: np.mean(grid[k]))
        runs = [R.train_and_score(X(fit), y(fit), [X(te)], [best[0]], [best[1]], 100 + i)[best][0] for i in range(a.seeds)]
        P[name] = np.mean(runs, 0)
        res[name] = {'D': D, 'N': best[0], 'epochs': best[1], 'val_AP': round(float(np.mean(grid[best])), 4),
                     'AP': S.metric_fn('AP')(P[name], yte, loc), 'R@20': S.recall_at_loc(P[name] / np.maximum(loc, 1), yte, loc, .2),
                     'Popt': S.metric_fn('Popt_density')(P[name], yte, loc)}
        print(name, res[name], round(time.time() - t0), 's', flush=True)
    res['enrichi vs statique'] = {k: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in
                                  S.paired_bootstrap(P['Rhazi enrichi'], P['Rhazi statique'], yte, loc, k, n=2000)]))
                                  for k in ['AP', 'R@20LOC_density', 'Popt_density']}
    out = ROOT / 'results' / 'rhazi'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{a.project}_full_test_scores.npz', names=d.loc[te, 'name'].to_numpy(), y=yte, loc=loc,
                        rhazi_statique=P['Rhazi statique'], rhazi_enrichi=P['Rhazi enrichi'])
    (out / f'{a.project}_full.json').write_text(json.dumps(res, indent=1, default=float)); print(json.dumps(res['enrichi vs statique']))


if __name__ == '__main__':
    main()

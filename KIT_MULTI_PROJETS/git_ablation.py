"""Étape 3b de la fiche (§2) : apport de chaque source d'information, même population, mêmes classifieurs.

Classes : fenêtres strictes d'Ant (entraînement 1.5, validation 1.6, test 1.7 : celles de STAR et Rhazi).
Variables Git : data_csv/git/<projet>.csv (classic_ml/git_features.py, commits antérieurs au tag de chaque version).

Configurations de la fiche :
  C1  20 métriques statiques
  C2  statiques + variations entre versions (x_t - x_{t-1}, x_{t-1} - x_{t-2})
  C3  statiques + Git (activité, co-modification, nombre d'auteurs)
  C4  statiques + variations + Git
  C5  meilleure de C3/C4 SUR LA VALIDATION + défauts antérieurs + propriété du code (owner_share, author_entropy)
Puis ablation par famille : statiques + une famille seule, et « tout » moins une famille.
Comptages en log1p ; standardisation dans le pipeline (LR) ; arbres sur les mêmes colonnes.
Classifieurs : régression logistique, ExtraTrees, Random Forest (hyperparamètre choisi par AP sur la validation),
réentraînement sur 1.5 + 1.6, 10 graines, UNE évaluation sur 1.7. Écarts appariés (bootstrap sur les classes).

Usage : python git_ablation.py --project ant  ->  results/git_ablation/<projet>.json + GIT_ABLATION_<PROJET>.md
"""
import argparse, json, sys, time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
from run_star import signed_log  # noqa: E402
from train import load  # noqa: E402
from tcn_vs_deltas import CLF  # noqa: E402
from git_features import FAMILIES  # noqa: E402
import stats as S  # noqa: E402

SPLITS = {'ant': (['1.5'], ['1.6'], '1.7')}
GIT_BASE = FAMILIES['activite'] + FAMILIES['comodif'] + ['authors', 'authors_all', 'matched']
EXTRA = FAMILIES['defauts'] + ['owner_share', 'author_entropy']
RATIO = {'owner_share', 'author_entropy', 'has_fix', 'matched'}
METS = ['AP', 'R@20LOC_density', 'Popt_density']


def block(d, g, cols):
    x = d['x'].numpy(); xt = x[:, -1]
    var = np.c_[xt - x[:, -2], x[:, -2] - x[:, -3]]
    gg = g.reindex(d['ids'])[cols].to_numpy(float) if cols else np.zeros((len(xt), 0))
    for j, c in enumerate(cols):
        if c not in RATIO:
            gg[:, j] = np.log1p(np.clip(gg[:, j], 0, None))
    return xt, var, gg


def design(d, g, var, cols):
    xt, v, gg = block(d, g, cols)
    return np.c_[xt, v, gg] if var else np.c_[xt, gg]


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=10)
    a.add_argument('--boot', type=int, default=2000); a = a.parse_args(); t0 = time.time()
    tr, va, te = SPLITS[a.project]
    G = pd.read_csv(ROOT / 'data_csv' / 'git' / f'{a.project}.csv', dtype={'version': str}).drop_duplicates(['name', 'version'])
    gv = {v: G[G.version == v].set_index('name') for v in G.version.unique()}
    ld = lambda v: {**(d := load(ROOT / 'data' / a.project / f'{a.project}-{v}.npz', 'cpu')), 'x': signed_log(d['x'])}
    D = {v: ld(v) for v in tr + va}
    X = lambda vs, var, cols: np.concatenate([design(D[v], gv[v], var, cols) for v in vs])
    Y = lambda vs: np.concatenate([D[v]['y'].numpy().astype(int) for v in vs])
    ap_ = lambda p, y: S.metric_fn('AP')(p, y, None)

    configs = {'C1': (False, []), 'C2': (True, []), 'C3': (False, GIT_BASE), 'C4': (True, GIT_BASE)}
    fam = {k: v + (['matched'] if k != 'activite' else []) for k, v in FAMILIES.items()}
    allg = [c for f in FAMILIES.values() for c in f] + ['matched']
    for k, cols in fam.items():
        configs[f'+{k}'] = (False, cols)
        configs[f'tout-{k}'] = (False, [c for c in allg if c not in FAMILIES[k]])
    configs['tout'] = (False, allg)

    def tune(var, cols):
        best = {}
        for m, (mk, grid) in CLF.items():
            if m == 'MLP':
                continue
            sc = {p: ap_(mk(p, 1).fit(X(tr, var, cols), Y(tr)).predict_proba(X(va, var, cols))[:, 1], Y(va)) for p in grid}
            best[m] = (max(sc, key=sc.get), round(max(sc.values()), 4))
        return best

    tuning = {c: tune(*v) for c, v in configs.items()}
    # C5 : on part de C3 ou C4, choisi sur la validation (AP moyenne des trois classifieurs)
    base = max(['C3', 'C4'], key=lambda c: np.mean([t[1] for t in tuning[c].values()]))
    configs['C5'] = (configs[base][0], GIT_BASE + EXTRA); tuning['C5'] = tune(*configs['C5'])
    print('[tune] C5 part de', base, flush=True)

    D[te] = ld(te); y = D[te]['y'].numpy().astype(int); loc = D[te]['loc'].astype(float)
    P = {}
    for c, (var, cols) in configs.items():
        Xf, yf, Xt = X(tr + va, var, cols), Y(tr + va), design(D[te], gv[te], var, cols)
        for m, (p, _) in tuning[c].items():
            P[f'{c}|{m}'] = np.mean([CLF[m][0](p, s).fit(Xf, yf).predict_proba(Xt)[:, 1] for s in range(100, 100 + a.seeds)], 0)
    rows = {k: {'AP': ap_(p, y), 'Popt': S.metric_fn('Popt_density')(p, y, loc),
                **{f'R@{b}': S.recall_at_loc(p / np.maximum(loc, 1), y, loc, b / 100) for b in (10, 20, 30)}} for k, p in P.items()}
    ref = lambda c: 'tout' if c.startswith('tout-') else 'C1'
    pairs = {}
    for k in P:
        c, m = k.split('|')
        if c in ('C1', 'tout') and ref(c) == c:
            if c == 'C1':
                continue
        r = ref(c) if c != 'tout' else 'C1'
        pairs[k] = {'ref': r, **{met: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in
                    S.paired_bootstrap(P[k], P[f'{r}|{m}'], y, loc, met, n=a.boot)])) for met in METS}}
    out = ROOT / 'results' / 'git_ablation'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{a.project}_test_scores.npz', ids=D[te]['ids'], y=y, loc=loc, **{k.replace('|', '__'): v for k, v in P.items()})
    (out / f'{a.project}.json').write_text(json.dumps({'C5_base': base, 'tuning': tuning, 'test': rows, 'pairs': pairs,
                                                       'seconds': round(time.time() - t0)}, indent=1))
    fr = lambda x, sg=False: (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    order = ['C1', 'C2', 'C3', 'C4', 'C5'] + [f'+{k}' for k in FAMILIES] + ['tout'] + [f'tout-{k}' for k in FAMILIES]
    md = [f'# Étape 3b — apport des variables Git ({a.project}, test {te} : {len(y)} classes, {int(y.sum())} défectueuses)', '',
          f'C5 part de {base} (choisi sur la validation). Écarts appariés contre C1, sauf « tout − famille » (contre « tout »). '
          f'Généré par `python git_ablation.py --project {a.project}`.', '']
    for m in ['LR', 'ET', 'RF']:
        md += [f'## {m}', '', '| Config. | AP | R@10 % LOC | R@20 % LOC | R@30 % LOC | Popt | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |', '|---|---|---|---|---|---|---|---|---|']
        for c in order:
            r = rows[f'{c}|{m}']; pr = pairs.get(f'{c}|{m}')
            dd = ' | '.join(f"{fr(pr[x]['diff'], True)} ({fr(pr[x]['p'])})" for x in METS) if pr else '— | — | —'
            md.append(f"| {c} | {fr(r['AP'])} | {fr(r['R@10'])} | {fr(r['R@20'])} | {fr(r['R@30'])} | {fr(r['Popt'])} | {dd} |")
        md.append('')
    (ROOT / f'GIT_ABLATION_{a.project.upper()}.md').write_text('\n'.join(md), encoding='utf-8')
    print('\n'.join(md)); print(f'{round(time.time() - t0)}s')


if __name__ == '__main__':
    main()

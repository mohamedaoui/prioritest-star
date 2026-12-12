"""Étape 5 : confirmation sur six projets réservés, selon PROTOCOLE_CONFIRMATION.md (fixé avant les résultats).

  python confirm.py --project xalan [--models tab|fusion|all]   ->  results/confirmation/<projet>.npz (scores de test)
  python confirm.py --report                                    ->  results/confirmation/summary.json + CONFIRMATION.md

Les scores de chaque modèle sont sauvés au fur et à mesure : relancer avec --models fusion ajoute la fusion sans
recalculer les modèles tabulaires.
"""
import argparse, itertools, json, sys, time
from pathlib import Path

import numpy as np
import torch
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
import git_ablation_full as GA  # noqa: E402
import adaptive_fusion as AF  # noqa: E402
from git_ablation import GIT_BASE  # noqa: E402
from tcn_vs_deltas import CLF  # noqa: E402
import stats as S  # noqa: E402

RESERVED = {'xalan': ['2.4', '2.5', '2.6', '2.7'], 'xerces': ['1.1', '1.2', '1.3', '1.4.4'], 'poi': ['1.5', '2.0', '2.5', '3.0'],
            'synapse': ['1.0', '1.1', '1.2'], 'velocity': ['1.4', '1.5', '1.6'], 'log4j': ['1.0', '1.1', '1.2']}
GA.VERS_OF.update(RESERVED)
TAB = [('LR', 'S'), ('ET', 'S'), ('RF', 'S'), ('ET', 'S+Git'), ('LR', 'S+E+G'), ('ET', 'S+E+G'), ('RF', 'S+E+G')]
METS = ['AP', 'R@20LOC_density', 'Popt_density']
HYP = [('H1', 'ET / S+E+G', 'LR / S', 'AP'), ('H2', 'ET / S+E+G', 'LR / S', 'R@20LOC_density'),
       ('H3a', 'ET / S+E+G', 'ET / S', 'AP'), ('H3b', 'ET / S+E+G', 'ET / S', 'R@20LOC_density'),
       ('H4', 'Fusion', 'ET / S+E+G', 'AP')]
OUT = ROOT / 'results' / 'confirmation'
ap_ = lambda p, y: S.metric_fn('AP')(p, y, None)


def fusion_variant():
    """Variante de l'étape 4 ayant la meilleure AP de validation moyenne sur Ant et Camel (règle du protocole)."""
    J = [json.loads((ROOT / 'results' / 'adaptive_fusion' / f'{p}.json').read_text())['tuning'] for p in ('ant', 'camel')]
    return max(J[0], key=lambda k: np.mean([j[k]['val_AP'] for j in J]))


def run(project, which, seeds=10):
    d, cols = AF.build(project); V = GA.VERS_OF[project]; TR, VA, TE = V[:-2], V[-2], V[-1]
    tr, va, te, fit = d.version.isin(TR), d.version == VA, d.version == TE, d.version.isin(TR + [VA])
    yv, yte = d.loc[va, 'y'].to_numpy(), d.loc[te, 'y'].to_numpy()
    f = OUT / f'{project}.npz'; OUT.mkdir(parents=True, exist_ok=True)
    P = dict(np.load(f, allow_pickle=True)) if f.exists() else {}
    meta = json.loads(str(P.pop('meta'))) if 'meta' in P else {}
    P = {k.replace('__', ' / '): v for k, v in P.items() if k not in ('y', 'loc', 'new', 'iso', 'names')}
    inputs = {'S': cols['S'], 'S+Git': cols['S'] + GIT_BASE, 'S+E+G': cols['S'] + cols['E'] + cols['G']}
    if which in ('tab', 'all'):
        for m, inp in TAB:
            X = lambda r: d.loc[r, inputs[inp]].to_numpy(float); mk, grid = CLF[m]
            p_ = max(grid, key=lambda p: ap_(mk(p, 1).fit(X(tr), d.loc[tr, 'y']).predict_proba(X(va))[:, 1], yv))
            P[f'{m} / {inp}'] = np.mean([mk(p_, s).fit(X(fit), d.loc[fit, 'y']).predict_proba(X(te))[:, 1] for s in range(100, 100 + seeds)], 0)
            meta[f'{m} / {inp}'] = {'param': p_}; print(project, m, inp, round(ap_(P[f'{m} / {inp}'], yte), 3), flush=True)
    if which in ('fusion', 'all'):
        name = fusion_variant(); torch.set_num_threads(1)
        cands = AF.VARIANTS[name]
        if isinstance(cands, str):           # variante avec alignement : on règle d'abord SupCon, puis λ2 (comme à l'étape 4)
            base = tune(AF.VARIANTS['adapt+SupCon'], d, cols, tr, va, yv)['cfg']
            cands = [{**base, 'l2': l2, 'align': cands.split(':')[2]} for l2 in (0.0, 0.05, 0.1)]
        t = tune(cands, d, cols, tr, va, yv)
        P['Fusion'] = np.mean([AF.train(t['cfg'], t['hp'], d, cols, fit, [te], s, t['epochs'])[0][t['epochs']][0]
                               for s in range(100, 100 + seeds)], 0)
        meta['Fusion'] = {'variante': name, **t}; print(project, 'Fusion', name, t, round(ap_(P['Fusion'], yte), 3), flush=True)
    meta['_'] = {'test': TE, 'n': int(len(yte)), 'defective': int(yte.sum()), 'new': int(d.loc[te, 'new_1'].sum()),
                 'git_matched': round(float(d.loc[te, 'matched'].gt(0).mean()), 3)}
    np.savez_compressed(f, y=yte, loc=d.loc[te, 'loc_raw'].to_numpy(), new=d.loc[te, 'new_1'].to_numpy() == 1,
                        iso=d.loc[te, 'isolated'].to_numpy() == 1, names=d.loc[te, 'name'].to_numpy(),
                        meta=json.dumps(meta, default=float), **{k.replace(' / ', '__'): v for k, v in P.items()})


def tune(cands, d, cols, tr, va, yv, tune_seeds=(1, 2)):
    best = None
    for cfg, hp in itertools.product(cands, AF.HP_GRID):
        curves = [AF.train(cfg, hp, d, cols, tr, [va], s)[0] for s in tune_seeds]
        for ep in curves[0]:
            v = np.mean([ap_(c[ep][0], yv) for c in curves])
            if best is None or v > best['val_AP']:
                best = {'cfg': cfg, 'hp': hp, 'epochs': ep, 'val_AP': round(float(v), 4)}
    return best


def report(n_boot=2000, keep=None, write=True):
    data = {}
    for p in (keep or RESERVED):
        f = OUT / f'{p}.npz'
        if f.exists():
            z = dict(np.load(f, allow_pickle=True)); meta = json.loads(str(z['meta']))
            data[p] = {'y': z['y'], 'loc': z['loc'].astype(float), 'new': z['new'], 'meta': meta,
                       'P': {k.replace('__', ' / '): v for k, v in z.items() if '__' in k or k == 'Fusion'}}
    models = [m for m in [f'{a} / {b}' for a, b in TAB] + ['Fusion'] if all(m in v['P'] for v in data.values())]
    rows = {p: {m: {'AP': ap_(v['P'][m], v['y']), 'R@20': S.recall_at_loc(v['P'][m] / np.maximum(v['loc'], 1), v['y'], v['loc'], .2),
                    'Popt': S.metric_fn('Popt_density')(v['P'][m], v['y'], v['loc']),
                    'AP_nouv': ap_(v['P'][m][v['new']], v['y'][v['new']]) if v['y'][v['new']].sum() else None}
                for m in models} for p, v in data.items()}
    hyp = {}
    for h, u, w, met in HYP:
        if u not in models or w not in models:
            continue
        per = {p: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in S.paired_bootstrap(v['P'][u], v['P'][w], v['y'], v['loc'], met, n=n_boot)]))
               for p, v in data.items()}
        # écart moyen sur les projets, bootstrap stratifié (classes retirées dans chaque projet, mêmes tirages pour u et w)
        fn = S.metric_fn(met); rng = np.random.default_rng(0); boots = []
        for _ in range(n_boot):
            ds = []
            for v in data.values():
                i = rng.integers(len(v['y']), size=len(v['y']))
                if v['y'][i].sum() == 0:
                    continue
                ds.append(fn(v['P'][u][i], v['y'][i], v['loc'][i]) - fn(v['P'][w][i], v['y'][i], v['loc'][i]))
            boots.append(np.mean(ds))
        diffs = [per[p]['diff'] for p in data]; boots = np.array(boots)
        hyp[h] = {'comparaison': f'{u} vs {w}', 'metrique': met, 'par_projet': per, 'moyenne': round(float(np.mean(diffs)), 4),
                  'ic95': [round(float(np.quantile(boots, .025)), 4), round(float(np.quantile(boots, .975)), 4)],
                  'p_bootstrap': round(float(min(1, 2 * min((boots <= 0).mean(), (boots >= 0).mean()))), 4),
                  'positifs': f'{sum(x > 0 for x in diffs)}/{len(diffs)}',
                  'p_wilcoxon': round(float(wilcoxon(diffs).pvalue), 4) if len(diffs) >= 5 and any(diffs) else None}
    rank = {met: {m: round(float(np.mean([sorted(models, key=lambda k: -rows[p][k][met]).index(m) + 1 for p in data])), 2) for m in models}
            for met in ['AP', 'R@20', 'Popt']}
    final = 'Fusion' if 'H4' in hyp and hyp['H4']['moyenne'] > 0 else 'ET / S+E+G'
    res = {'projets': {p: v['meta']['_'] for p, v in data.items()}, 'tests': rows, 'hypotheses': hyp, 'rang_moyen': rank,
           'modele_retenu': final, 'fusion': {p: v['meta'].get('Fusion') for p, v in data.items()}}
    if not write:
        return res
    (OUT / 'summary.json').write_text(json.dumps(res, indent=1, default=float))
    fr = lambda x, sg=False: '—' if x is None else (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    md = ['# Étape 5 — confirmation sur six projets réservés', '',
          'Protocole fixé avant les résultats : `PROTOCOLE_CONFIRMATION.md`. Généré par `python confirm.py --report`.', '',
          '| Projet | Test | Classes | Défectueuses | Nouvelles | Source Git retrouvé |', '|---|---|---|---|---|---|']
    md += [f"| {p} | {m['test']} | {m['n']} | {m['defective']} | {m['new']} | {round(100 * m['git_matched'])} % |" for p, m in res['projets'].items()]
    md += ['', '## Hypothèses (écart apparié ; moyenne des projets avec IC 95 % stratifié)', '',
           '| Hyp. | Comparaison | Métrique | ' + ' | '.join(data) + ' | Moyenne [IC 95 %] | p (bootstrap) | Projets > 0 | p (Wilcoxon) |',
           '|---|---|---|' + '---|' * len(data) + '---|---|---|---|']
    for h, r in hyp.items():
        md.append(f"| {h} | {r['comparaison']} | {r['metrique'].replace('LOC_density', ' % LOC').replace('_density', '')} | "
                  + ' | '.join(f"{fr(r['par_projet'][p]['diff'], True)} ({fr(r['par_projet'][p]['p'])})" for p in data)
                  + f" | {fr(r['moyenne'], True)} [{fr(r['ic95'][0], True)} ; {fr(r['ic95'][1], True)}] | {fr(r['p_bootstrap'])} | {r['positifs']} | {fr(r['p_wilcoxon'])} |")
    for met, lab in [('AP', 'AP'), ('R@20', 'Rappel à 20 % des LOC'), ('Popt', 'Popt')]:
        md += ['', f'## {lab} par projet', '', '| Modèle | ' + ' | '.join(data) + ' | Rang moyen |', '|---|' + '---|' * (len(data) + 1)]
        md += [f'| {m} | ' + ' | '.join(fr(rows[p][m][met]) for p in data) + f' | {fr(rank[met][m])} |' for m in models]
    md += ['', '## AP sur les classes nouvelles', '', '| Modèle | ' + ' | '.join(data) + ' |', '|---|' + '---|' * len(data)]
    md += [f'| {m} | ' + ' | '.join(fr(rows[p][m]['AP_nouv']) for p in data) + ' |' for m in models]
    md += ['', f'Modèle retenu selon la règle du protocole : **{final}**.']
    (ROOT / 'CONFIRMATION_TABLES.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


SUBSETS = {'six projets (protocole initial)': list(RESERVED),
           'sans POI (POI 3.0 était la version de test de la première partie)': ['xalan', 'xerces', 'synapse', 'velocity', 'log4j'],
           'sans Xalan ni Log4j (plus de 90 % de classes défectueuses)': ['xerces', 'poi', 'synapse', 'velocity'],
           'sans POI, Xalan ni Log4j': ['xerces', 'synapse', 'velocity']}


def report_subsets(n_boot=2000):
    """Corrections de l'encadrante : mêmes scores de test, hypothèses recalculées sur des sous-ensembles de projets."""
    fr = lambda x, sg=False: '—' if x is None else (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    out, md = {}, ['# Étape 5 — hypothèses sur des sous-ensembles de projets réservés', '',
                   'Mêmes scores de test que `CONFIRMATION_TABLES.md` ; seul l\'ensemble de projets change. Généré par '
                   '`python confirm.py --subsets`.', '',
                   '| Projets | Hyp. | Comparaison | Métrique | Moyenne [IC 95 %] | p (bootstrap) | Projets > 0 | p (Wilcoxon) |',
                   '|---|---|---|---|---|---|---|---|']
    for lab, keep in SUBSETS.items():
        r = report(n_boot, keep, write=False); out[lab] = {'projets': keep, 'hypotheses': r['hypotheses'], 'rang_moyen': r['rang_moyen']}
        for h, x in r['hypotheses'].items():
            md.append(f"| {lab} ({len(keep)}) | {h} | {x['comparaison']} | {x['metrique'].replace('LOC_density', ' % LOC').replace('_density', '')} | "
                      f"{fr(x['moyenne'], True)} [{fr(x['ic95'][0], True)} ; {fr(x['ic95'][1], True)}] | {fr(x['p_bootstrap'])} | "
                      f"{x['positifs']} | {fr(x['p_wilcoxon'])} |")
    (OUT / 'summary_subsets.json').write_text(json.dumps(out, indent=1, default=float))
    (ROOT / 'CONFIRMATION_SOUS_ENSEMBLES.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--project'); a.add_argument('--models', default='tab', choices=['tab', 'fusion', 'all'])
    a.add_argument('--report', action='store_true'); a.add_argument('--subsets', action='store_true'); a = a.parse_args()
    report_subsets() if a.subsets else report() if a.report else run(a.project, a.models)

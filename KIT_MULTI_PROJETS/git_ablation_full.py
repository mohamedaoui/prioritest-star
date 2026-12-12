"""Étape 3b, suite : la même ablation Git sur TOUTES les classes d'Ant, classes nouvelles comprises (fiche §2 et §3).

Population : CSV PROMISE d'Ant (data_csv/ant), aucune classe exclue (pas de fenêtre stricte ; les doublons exacts
entre classes distinctes sont gardés, car ce sont des classes réelles à inspecter).
Partition chronologique : entraînement 1.3–1.5, validation 1.6 (réglage), réentraînement 1.3–1.6, test 1.7 (745 classes).
Variations entre versions : x_t - x_{t-1} et x_{t-1} - x_{t-2} de la MÊME classe (appariée par nom). Pour une classe
nouvelle, la variation vaut 0 après standardisation ET un masque (new_1, new_2) le signale, pour distinguer « pas
d'historique » de « aucune variation ». Le label de bug de la version précédente n'est PAS utilisé (risque de fuite :
il compte des défauts trouvés après la sortie de la version précédente, éventuellement après celle de la version
cible) ; les défauts antérieurs viennent uniquement de Git, datés avant le tag.
Métriques : signed_log comme pour les fenêtres ; Git en log1p (sauf ratios et indicateurs).
Mêmes configurations et classifieurs que git_ablation.py.

Usage : python git_ablation_full.py  ->  results/git_ablation/ant_full.json + GIT_ABLATION_ANT_FULL.md
"""
import json, sys, time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
from tcn_vs_deltas import CLF  # noqa: E402
from git_features import FAMILIES  # noqa: E402
from git_ablation import GIT_BASE, EXTRA, RATIO, METS  # noqa: E402
import stats as S  # noqa: E402

PROJECT = 'ant'
VERS_OF = {'ant': ['1.3', '1.4', '1.5', '1.6', '1.7'], 'camel': ['1.0', '1.2', '1.4', '1.6']}
VERS = VERS_OF[PROJECT]; TR, VA, TE = VERS[:-2], [VERS[-2]], VERS[-1]
FEAT = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'lcom3', 'loc', 'dam', 'moa', 'mfa', 'cam', 'ic', 'cbm',
        'amc', 'max_cc', 'avg_cc']
slog = lambda a: np.sign(a) * np.log1p(np.abs(a))


def table():
    global VERS, TR, VA, TE
    VERS = VERS_OF[PROJECT]; TR, VA, TE = VERS[:-2], [VERS[-2]], VERS[-1]
    fr = []
    for v in VERS:
        d = pd.read_csv(ROOT / 'data_csv' / PROJECT / f'{PROJECT}-{v}.csv'); d['version'] = v; d['row'] = range(len(d)); fr.append(d)
    d = pd.concat(fr, ignore_index=True); d['y'] = (d['bug'] > 0).astype(int)
    d[FEAT] = slog(d[FEAT].astype(float)); d['loc_raw'] = np.expm1(d['loc'].abs())
    one = d.drop_duplicates(['name', 'version']).set_index(['name', 'version'])[FEAT]
    for lag in (1, 2):
        prev = [VERS[VERS.index(v) - lag] if VERS.index(v) >= lag else None for v in d.version]
        keys = list(zip(d.name, prev)); ok = np.array([k in one.index for k in keys])
        P = np.zeros((len(d), len(FEAT)))
        P[ok] = one.loc[[k for k, o in zip(keys, ok) if o]].to_numpy()
        d[f'new_{lag}'] = (~ok).astype(int)
        if lag == 1:
            d[[f'd1_{f}' for f in FEAT]] = np.where(ok[:, None], d[FEAT].to_numpy() - P, 0); P1, ok1 = P, ok
        else:
            d[[f'd2_{f}' for f in FEAT]] = np.where((ok & ok1)[:, None], P1 - P, 0)
    g = pd.read_csv(ROOT / 'data_csv' / 'git' / f'{PROJECT}.csv', dtype={'version': str}).drop_duplicates(['name', 'version'])
    d = d.merge(g, on=['name', 'version'], how='left')
    gcols = [c for f in FAMILIES.values() for c in f] + ['matched']
    d[gcols] = d[gcols].fillna(0)
    for c in gcols:
        if c not in RATIO:
            d[c] = np.log1p(d[c].clip(lower=0))
    return d


def main():
    global PROJECT
    if len(sys.argv) > 2 and sys.argv[1] == '--project':
        PROJECT = sys.argv[2]
    t0 = time.time(); d = table(); VAR = [f'd1_{f}' for f in FEAT] + [f'd2_{f}' for f in FEAT] + ['new_1', 'new_2']
    fam = {k: v + (['matched'] if k != 'activite' else []) for k, v in FAMILIES.items()}
    allg = [c for f in FAMILIES.values() for c in f] + ['matched']
    configs = {'C1': [], 'C2': VAR, 'C3': GIT_BASE, 'C4': VAR + GIT_BASE}
    for k, cols in fam.items():
        configs[f'+{k}'] = cols; configs[f'tout-{k}'] = [c for c in allg if c not in FAMILIES[k]]
    configs['tout'] = allg
    part = lambda vs: d[d.version.isin(vs)]
    X = lambda vs, cols: part(vs)[FEAT + cols].to_numpy(float); Y = lambda vs: part(vs)['y'].to_numpy()
    ap_ = lambda p, y: S.metric_fn('AP')(p, y, None)

    def tune(cols):
        best = {}
        for m in ['LR', 'ET', 'RF']:
            mk, grid = CLF[m]
            sc = {p: ap_(mk(p, 1).fit(X(TR, cols), Y(TR)).predict_proba(X(VA, cols))[:, 1], Y(VA)) for p in grid}
            best[m] = (max(sc, key=sc.get), round(max(sc.values()), 4))
        return best

    tuning = {c: tune(cols) for c, cols in configs.items()}
    base = max(['C3', 'C4'], key=lambda c: np.mean([t[1] for t in tuning[c].values()]))
    configs['C5'] = configs[base] + EXTRA; tuning['C5'] = tune(configs['C5'])
    te = part([TE]); y = te['y'].to_numpy(); loc = te['loc_raw'].to_numpy(); P = {}
    for c, cols in configs.items():
        Xf, yf, Xt = X(TR + VA, cols), Y(TR + VA), te[FEAT + cols].to_numpy(float)
        for m, (p, _) in tuning[c].items():
            P[f'{c}|{m}'] = np.mean([CLF[m][0](p, s).fit(Xf, yf).predict_proba(Xt)[:, 1] for s in range(100, 110)], 0)
    rows = {k: {'AP': ap_(p, y), 'Popt': S.metric_fn('Popt_density')(p, y, loc),
                **{f'R@{b}': S.recall_at_loc(p / np.maximum(loc, 1), y, loc, b / 100) for b in (10, 20, 30)}} for k, p in P.items()}
    pairs = {}
    for k in P:
        c, m = k.split('|')
        if c == 'C1':
            continue
        r = 'tout' if c.startswith('tout-') else 'C1'
        pairs[k] = {met: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in S.paired_bootstrap(P[k], P[f'{r}|{m}'], y, loc, met, n=2000)]))
                    for met in METS}
    new = te['new_1'].to_numpy() == 1
    sub = {k: {'AP_nouvelles': ap_(p[new], y[new]), 'AP_anciennes': ap_(p[~new], y[~new])} for k, p in P.items()}
    out = ROOT / 'results' / 'git_ablation'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{PROJECT}_full_test_scores.npz', names=te['name'].to_numpy(), y=y, loc=loc, new=new, **{k.replace('|', '__'): v for k, v in P.items()})
    (out / f'{PROJECT}_full.json').write_text(json.dumps({'C5_base': base, 'tuning': tuning, 'test': rows, 'pairs': pairs, 'by_age': sub,
                                                   'n_test': int(len(y)), 'defective': int(y.sum()), 'new_classes': int(new.sum()),
                                                   'defective_new': int(y[new].sum()), 'seconds': round(time.time() - t0)}, indent=1))
    fr = lambda x, sg=False: (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    order = ['C1', 'C2', 'C3', 'C4', 'C5'] + [f'+{k}' for k in FAMILIES] + ['tout'] + [f'tout-{k}' for k in FAMILIES]
    md = [f'# Étape 3b — ablation Git sur toutes les classes de {PROJECT} {TE} ({len(y)} classes, {int(y.sum())} défectueuses ; '
          f'{int(new.sum())} nouvelles, dont {int(y[new].sum())} défectueuses)', '',
          f'Entraînement {TR[0]}–{TR[-1]}, validation {VA[0]}, test {TE}. C5 part de {base}. Écarts appariés contre C1, sauf « tout − famille » '
          '(contre « tout »). AP nouv. / anc. : AP sur les classes nouvelles dans la version de test et sur les autres. '
          f'Généré par `python git_ablation_full.py --project {PROJECT}`.', '']
    for m in ['LR', 'ET', 'RF']:
        md += [f'## {m}', '', '| Config. | AP | AP nouv. / anc. | R@10 % LOC | R@20 % LOC | R@30 % LOC | Popt | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |',
               '|---|---|---|---|---|---|---|---|---|---|']
        for c in order:
            k = f'{c}|{m}'; r = rows[k]; pr = pairs.get(k)
            dd = ' | '.join(f"{fr(pr[x]['diff'], True)} ({fr(pr[x]['p'])})" for x in METS) if pr else '— | — | —'
            md.append(f"| {c} | {fr(r['AP'])} | {fr(sub[k]['AP_nouvelles'])} / {fr(sub[k]['AP_anciennes'])} | {fr(r['R@10'])} | "
                      f"{fr(r['R@20'])} | {fr(r['R@30'])} | {fr(r['Popt'])} | {dd} |")
        md.append('')
    (ROOT / f'GIT_ABLATION_{PROJECT.upper()}_FULL.md').write_text('\n'.join(md), encoding='utf-8'); print('\n'.join(md)); print(f'{round(time.time() - t0)}s')


if __name__ == '__main__':
    main()

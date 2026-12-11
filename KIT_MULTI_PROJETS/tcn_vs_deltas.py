"""Étape 3a de la fiche (§3) : le TCN apporte-t-il plus que les simples variations entre versions ?

Mêmes classes (fenêtres strictes, celles de STAR et de Rhazi), mêmes partitions, mêmes classifieurs, même budget de
réglage. Seules les variables temporelles changent :
  T0  aucune : les 20 métriques de la version cible x_t ;
  T1  concaténation brute des trois versions : x_{t-2}, x_{t-1}, x_t ;
  T2  différences explicites : x_t, x_t - x_{t-1}, x_{t-1} - x_{t-2} ;
  T3  représentation apprise par le TCN : x_t + z_T (32 nombres) ;
  T3s comme T3, mais avec le seul score de risque du TCN (l'intégration « TCN comme variable » du mail du 05/12).
Toutes les métriques sont déjà en signed_log (comme pour tous les modèles), puis standardisées dans le pipeline.

TCN sans fuite : branche temporelle de STAR (configuration A2 déjà réglée SANS le test : results/phase1/ant/tuning.json,
results/retune/camel_tuning.json). Pour les classes d'entraînement, z_T et le score sont calculés HORS PLI (5 plis : TCN
entraîné sur 4/5, appliqué au 1/5 restant) ; pour la validation et le test, par un TCN entraîné sur tout l'entraînement.
Le classifieur ne voit donc jamais une variable calculée avec son propre label. Une graine = un TCN + un classifieur ;
les probabilités de 10 graines sont moyennées.

Classifieurs : régression logistique, ExtraTrees, Random Forest, petit MLP (32 neurones) ; hyperparamètre choisi par AP
sur la validation (Ant 1.5 -> 1.6) ou sur 3 plis de la version d'entraînement (Camel 1.4), puis réentraînement et UNE
évaluation sur le test.

Usage : python tcn_vs_deltas.py --project ant      ->  results/tcn_vs_deltas/<projet>.json + TCN_VS_DELTAS_<PROJET>.md
"""
import argparse, itertools, json, sys, time
from pathlib import Path

import numpy as np
import torch
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from run_star import signed_log, score_of  # noqa: E402
from retune_project import fit  # noqa: E402
from train import load  # noqa: E402
import stats as S  # noqa: E402

SPLITS = {'ant': {'train': ['1.5'], 'val': ['1.6'], 'test': '1.7', 'tcn': 'results/phase1/ant/tuning.json'},
          'camel': {'train': ['1.4'], 'val': None, 'test': '1.6', 'tcn': 'results/retune/camel_tuning.json'}}
CONFIGS = ['T0', 'T1', 'T2', 'T3', 'T3s']
CLF = {
    'LR': (lambda p, s: make_pipeline(StandardScaler(), LogisticRegression(C=p, class_weight='balanced', max_iter=5000)),
           [.003, .01, .03, .1, .3, 1.]),
    'ET': (lambda p, s: ExtraTreesClassifier(500, min_samples_leaf=p, class_weight='balanced_subsample', random_state=s, n_jobs=2),
           [1, 3, 5, 10]),
    'RF': (lambda p, s: RandomForestClassifier(500, min_samples_leaf=p, class_weight='balanced_subsample', random_state=s, n_jobs=2),
           [1, 3, 5, 10]),
    'MLP': (lambda p, s: make_pipeline(StandardScaler(), MLPClassifier((32,), alpha=p, max_iter=2000, early_stopping=False, random_state=s)),
            [1e-3, 1e-2, 1e-1, 1.]),
}


def merge(ds):
    """Concatène plusieurs fenêtres en un seul jeu (le TCN A2 n'utilise pas le graphe)."""
    return {'x': torch.cat([d['x'] for d in ds]), 'y': torch.cat([d['y'] for d in ds]),
            'edges': torch.zeros(2, 0, dtype=torch.long), 'loc': np.concatenate([d['loc'] for d in ds])}


def tcn_feats(t, d_fit, idx_fit, d_apply, seed):
    """Entraîne le TCN sur d_fit[idx_fit] et renvoie (z_T, score) pour toutes les classes de d_apply."""
    net, _ = fit(t['cfg'], t['hp'], d_fit, torch.as_tensor(idx_fit), t['epochs'], seed)
    with torch.no_grad():
        out = net(d_apply['x'], d_apply['edges'])
    return out['temporal'].numpy(), score_of(out, t['cfg']).numpy()


def oof_tcn(t, d, seed, k=5):
    y = d['y'].numpy().astype(int); Z = np.zeros((len(y), 32)); sc = np.zeros(len(y))
    for i, j in StratifiedKFold(k, shuffle=True, random_state=seed).split(np.zeros(len(y)), y):
        z, s = tcn_feats(t, d, i, d, seed); Z[j], sc[j] = z[j], s[j]
    return Z, sc


def design(d, cfg, z=None, s=None):
    x = d['x'].numpy(); xt = x[:, -1]
    return {'T0': xt, 'T1': x.reshape(len(x), -1), 'T2': np.c_[xt, xt - x[:, -2], x[:, -2] - x[:, -3]],
            'T3': None if z is None else np.c_[xt, z], 'T3s': None if s is None else np.c_[xt, s]}[cfg]


def all_designs(t, d_tr, d_ap, seed):
    """Variables pour l'entraînement (TCN hors pli) et pour un jeu d'application (TCN entraîné sur tout d_tr)."""
    Ztr, Str = oof_tcn(t, d_tr, seed)
    Zap, Sap = tcn_feats(t, d_tr, np.arange(len(d_tr['y'])), d_ap, seed)
    return ({c: design(d_tr, c, Ztr, Str) for c in CONFIGS}, {c: design(d_ap, c, Zap, Sap) for c in CONFIGS})


def ap(p, y):
    return S.metric_fn('AP')(p, y, None)


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=10)
    a.add_argument('--boot', type=int, default=2000); a = a.parse_args(); torch.set_num_threads(2); t0 = time.time()
    sp = SPLITS[a.project]; tcn = json.loads((ROOT / sp['tcn']).read_text())['A2_TCN_BCE']
    ld = lambda v: {**(d := load(ROOT / 'data' / a.project / f'{a.project}-{v}.npz', 'cpu')), 'x': signed_log(d['x'])}

    # 1. réglage (le test n'est pas chargé) — TCN et classifieur avec la graine 1
    d_tr = merge([ld(v) for v in sp['train']]); ytr = d_tr['y'].numpy().astype(int); tuning = {}
    if sp['val']:
        d_v = merge([ld(v) for v in sp['val']]); yv = d_v['y'].numpy().astype(int)
        Ftr, Fv = all_designs(tcn, d_tr, d_v, 1)
        for c, (m, (mk, grid)) in itertools.product(CONFIGS, CLF.items()):
            sc = {p: ap(mk(p, 1).fit(Ftr[c], ytr).predict_proba(Fv[c])[:, 1], yv) for p in grid}
            tuning[f'{c}|{m}'] = max(sc, key=sc.get)
    else:
        folds = list(StratifiedKFold(3, shuffle=True, random_state=0).split(np.zeros(len(ytr)), ytr)); sub = {}
        for i, j in folds:
            di = {**d_tr, 'x': d_tr['x'][i], 'y': d_tr['y'][i]}; dj = {**d_tr, 'x': d_tr['x'][j], 'y': d_tr['y'][j]}
            Fi, Fj = all_designs(tcn, di, dj, 1)
            for c, (m, (mk, grid)) in itertools.product(CONFIGS, CLF.items()):
                for p in grid:
                    sub.setdefault((c, m, p), []).append(ap(mk(p, 1).fit(Fi[c], ytr[i]).predict_proba(Fj[c])[:, 1], ytr[j]))
        for c, m in itertools.product(CONFIGS, CLF):
            tuning[f'{c}|{m}'] = max(CLF[m][1], key=lambda p: np.mean(sub[(c, m, p)]))
    print('[tune]', tuning, flush=True)

    # 2. réentraînement (entraînement + validation pour Ant), 10 graines ; 3. une évaluation sur le test
    d_fit = merge([ld(v) for v in sp['train'] + (sp['val'] or [])]); yfit = d_fit['y'].numpy().astype(int)
    d_te = ld(sp['test']); y = d_te['y'].numpy().astype(int); loc = d_te['loc'].astype(float)
    probs = {k: [] for k in tuning}
    for s in range(100, 100 + a.seeds):
        Ff, Ft = all_designs(tcn, d_fit, d_te, s)
        for k, p in tuning.items():
            c, m = k.split('|'); probs[k].append(CLF[m][0](p, s).fit(Ff[c], yfit).predict_proba(Ft[c])[:, 1])
    P = {k: np.mean(v, 0) for k, v in probs.items()}
    rows = {k: {'AP': ap(p, y), 'Popt': S.metric_fn('Popt_density')(p, y, loc),
                **{f'R@{b}': S.recall_at_loc(p / np.maximum(loc, 1), y, loc, b / 100) for b in (10, 20, 30)}} for k, p in P.items()}
    pairs = {}
    for k in P:
        c, m = k.split('|')
        if c == 'T0':
            continue
        pairs[k] = {}
        for met in ['AP', 'R@20LOC_density', 'Popt_density']:
            dlt, lo, hi, pv = S.paired_bootstrap(P[k], P[f'T0|{m}'], y, loc, met, n=a.boot)
            pairs[k][met] = {'diff': round(dlt, 4), 'CI95': [round(lo, 4), round(hi, 4)], 'p': round(pv, 3)}
    out = ROOT / 'results' / 'tcn_vs_deltas'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{a.project}_test_scores.npz', ids=d_te['ids'], y=y, loc=loc, **{k.replace('|', '__'): v for k, v in P.items()})
    (out / f'{a.project}.json').write_text(json.dumps({'tuning': tuning, 'test': rows, 'vs_T0': pairs, 'n': int(len(y)),
                                                       'defective': int(y.sum()), 'seconds': round(time.time() - t0)}, indent=1))
    fr = lambda x, sg=False: (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    md = [f'# Étape 3a — TCN ou simples différences ? ({a.project}, test {sp["test"]} : {len(y)} classes, {int(y.sum())} défectueuses)', '',
          'T0 : 20 métriques de la version cible ; T1 : trois versions concaténées ; T2 : x_t et deux différences ; '
          'T3 : x_t + représentation du TCN (hors pli) ; T3s : x_t + score du TCN. Probabilité moyenne de 10 graines. '
          f'Généré par `python tcn_vs_deltas.py --project {a.project}`.', '']
    for m in CLF:
        md += [f'## {m}', '', '| Config. | AP | R@10 % LOC | R@20 % LOC | R@30 % LOC | Popt | ΔAP vs T0 (p) | ΔR@20 vs T0 (p) | ΔPopt vs T0 (p) |',
               '|---|---|---|---|---|---|---|---|---|']
        for c in CONFIGS:
            r = rows[f'{c}|{m}']; pr = pairs.get(f'{c}|{m}')
            dd = ' | '.join(f"{fr(pr[x]['diff'], True)} ({fr(pr[x]['p'])})" for x in ['AP', 'R@20LOC_density', 'Popt_density']) if pr else '— | — | —'
            md.append(f"| {c} | {fr(r['AP'])} | {fr(r['R@10'])} | {fr(r['R@20'])} | {fr(r['R@30'])} | {fr(r['Popt'])} | {dd} |")
        md.append('')
    (ROOT / f'TCN_VS_DELTAS_{a.project.upper()}.md').write_text('\n'.join(md), encoding='utf-8')
    print('\n'.join(md)); print(f'{round(time.time() - t0)}s')


if __name__ == '__main__':
    main()

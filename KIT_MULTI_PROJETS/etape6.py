"""Retour du 17/12/2026 : tâches A à D, sur les versions de VALIDATION uniquement (aucune version de test n'est lue).

Règles fixées AVANT tout calcul (pré-enregistrées dans ce fichier, commit daté) :
  * Plis de validation (tâche A) : pour un projet de versions V1 < ... < Vn (Vn = test), les plis sont
    (V1..V_{i-1} -> V_i) pour les deux dernières versions avant le test quand elles existent :
      Ant   : 1.3–1.4 -> 1.5 ; 1.3–1.5 -> 1.6        Camel : 1.0 -> 1.2 ; 1.0–1.2 -> 1.4
    (projets à trois versions : un seul pli possible). L'entraînement d'un pli utilise TOUTES les versions antérieures.
  * Anti-fuite : la table est construite sans la version de test (le CSV de test n'est jamais ouvert) ; check_no_leak()
    vérifie qu'aucun pli ne contient la version de test, ni en entraînement ni en validation, et que chaque pli
    n'entraîne que sur des versions antérieures à sa version de validation. tests/test_etape6_leakage.py l'automatise.
  * Choix des réglages : AP moyenne sur les plis (graine de réglage 1 pour les modèles à graine ; fusion : 2 graines).
    Les métriques rapportées sont celles des plis de validation au réglage choisi (moyenne des plis et détail par pli) :
    ce sont des valeurs de validation, optimistes par construction, qui servent à comparer, pas à conclure.
  * Ordre d'inspection (tâche C) : score / LOC^γ, γ dans {0 ; 0,25 ; 0,5 ; 0,75 ; 1 ; 1,25 ; 1,5}, choisi par modèle sur
    le Popt moyen des plis (le Popt couvre tous les budgets ; R@20 est rapporté à côté). γ = 1 partout ailleurs.
  * Population : toutes les classes ; « fenêtre stricte » = classes présentes dans les deux versions précédentes
    (new_1 = new_2 = 0), rapportée à part.
  * Entrées : celles retenues par la règle des étapes 4–5 (configuration R0 de retour_encadrante.py) : vue S (20
    métriques), vue E (variations, Git, co-modification), vue G (graphe d'imports). LR20 = LR sur les 20 métriques ;
    LR3, ET3, LGBM3 = mêmes modèles sur les trois vues concaténées ; Fusion = fusion adaptative à trois vues.
  * Tâche D : ajout de prev_bug (label de la classe dans la version précédente, 0 si absente) et de l'activité récente
    (commits et lignes modifiées dans les 30 / 90 jours avant la sortie), un groupe à la fois, puis tous ensemble.

Usage :
  python etape6.py A --project ant            tâche A (+ LGBM3 et γ de la tâche C)  -> results/etape6/A_<p>.json/.npz
  python etape6.py strict --project ant       tâche A, fenêtres strictes            -> results/etape6/S_<p>.json
  python etape6.py B --project ant            tâche B, Rhazi sur toutes les classes -> results/etape6/B_<p>.json
  python etape6.py B2 --project ant           tâche B, découpage aléatoire vs chronologique -> results/etape6/B2_<p>.json
  python etape6.py D --project ant            tâche D, ablation                     -> results/etape6/D_<p>.json
  python etape6.py export-tabpfn              entrées et plis pour TabPFN sur Colab -> results/etape6/tabpfn_inputs/
  python etape6.py report                     -> ETAPE6_VALIDATION.md
"""
import argparse, itertools, json, sys, time, warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
warnings.filterwarnings('ignore')
import retour_encadrante as RE  # noqa: E402
import stats as S  # noqa: E402

import os
OUT = ROOT / 'results' / os.environ.get('E6_OUT', 'etape6')   # E6_OUT : dossier séparé pour une relance (Colab)
GAMMAS = [0, .25, .5, .75, 1, 1.25, 1.5]
FEAT = RE.FEAT
ADD = {'prev_bug': ['prev_bug'], 'act30': ['commits_30d', 'churn_30d'], 'act90': ['commits_90d', 'churn_90d']}
COUNTS = ['commits_30d', 'churn_30d', 'commits_90d', 'churn_90d']
ap_ = RE.ap_


# ---------------------------------------------------------------------------------------------------- plis et données
def folds(project):
    V = RE.VERS_OF[project]
    return [(V[:i], V[i]) for i in range(max(1, len(V) - 3), len(V) - 1)]


def check_no_leak(project, d=None):
    V = RE.VERS_OF[project]; test = V[-1]; F = folds(project)
    assert F, f'{project} : aucun pli'
    for tr, va in F:
        assert test not in tr and va != test, f'{project} : le pli {tr} -> {va} contient la version de test'
        assert all(V.index(v) < V.index(va) for v in tr), f'{project} : entraînement postérieur à la validation'
    if d is not None:
        assert test not in set(d['version']), f'{project} : la table contient la version de test'
    return True


def load(project):
    """Table de retour_encadrante.table() SANS la version de test : la liste des versions est tronquée pendant la
    construction, donc le CSV de test n'est jamais ouvert. Ajoute prev_bug et l'activité récente (tâche D)."""
    V = RE.VERS_OF[project]; RE.VERS_OF[project] = V[:-1]
    try:
        d = RE.table(project)
    finally:
        RE.VERS_OF[project] = V
    lab = dict(zip(zip(d.name, d.version), d.y))
    prev = {v: (V[V.index(v) - 1] if V.index(v) else None) for v in V}
    d['prev_bug'] = [lab.get((n, prev[v]), 0) for n, v in zip(d.name, d.version)]
    rec = pd.read_csv(ROOT / 'data_csv' / 'recent' / f'{project}.csv', dtype={'version': str})
    d = d.merge(rec, on=['name', 'version'], how='left'); d[COUNTS] = d[COUNTS].fillna(0)
    d['strict'] = ((d.new_1 == 0) & (d.new_2 == 0)).astype(int); d['row_id'] = range(len(d))
    check_no_leak(project, d)
    return d.reset_index(drop=True)


def represent(d, add=()):
    """Entrées R0 ; `add` = noms de groupes de ADD ajoutés à la vue évolutive."""
    r, cols = RE.represent(d, 'R0'); cols = {k: list(v) for k, v in cols.items()}
    for g in add:
        for c in ADD[g]:
            r[c] = np.log1p(d[c].clip(lower=0).to_numpy(float)) if c in COUNTS else d[c].to_numpy(float)
            cols['E'].append(c)
    return r, cols


def fold_masks(project, d):
    return [(d.version.isin(tr).to_numpy(), (d.version == va).to_numpy(), va) for tr, va in folds(project)]


# ---------------------------------------------------------------------------------------------------- métriques
def metr(p, y, loc, gamma=1.0):
    p, y, loc = np.asarray(p, float), np.asarray(y, int), np.maximum(np.asarray(loc, float), 1)
    s = p * loc ** (1 - gamma)                     # s / LOC = p / LOC^γ : ordre d'inspection voulu
    return {'AP': ap_(p, y), 'R@20': RE.budget(s, y, loc, .2)[0], 'Popt': S.metric_fn('Popt_density')(s, y, loc)}


def fold_metrics(preds, d, masks, sub=None, gamma=1.0):
    out = {}
    for (_, va, v) in masks:
        m = va & (sub if sub is not None else True)
        if m.sum() == 0 or d.loc[m, 'y'].nunique() < 2:
            continue
        p = preds[v][(sub[va] if sub is not None else np.ones(va.sum(), bool))]
        out[v] = metr(p, d.loc[m, 'y'], d.loc[m, 'loc_raw'], gamma)
    if out:
        out['mean'] = {k: float(np.mean([out[v][k] for v in out])) for k in ('AP', 'R@20', 'Popt')}
    return out


# ---------------------------------------------------------------------------------------------------- modèles tabulaires
def lgbm(p, s):
    from lightgbm import LGBMClassifier
    nl, mcs, ne = p
    return LGBMClassifier(n_estimators=ne, learning_rate=0.05, num_leaves=nl, min_child_samples=mcs, subsample=0.8,
                          subsample_freq=1, colsample_bytree=0.8, class_weight='balanced', random_state=s, n_jobs=2, verbose=-1)


TAB = {'LR20': ('S20', *RE.CLF['LR']), 'LR3': ('SEG', *RE.CLF['LR']), 'ET3': ('SEG', *RE.CLF['ET']),
       'LGBM3': ('SEG', lgbm, list(itertools.product([7, 15, 31], [10, 20, 40], [100, 300])))}


def Xof(d, cols, kind):
    return d[FEAT].to_numpy(float) if kind == 'S20' else d[cols['S'] + cols['E'] + cols['G']].to_numpy(float)


def run_tab(name, d, cols, masks, eval_seeds=5, last_only=False):
    """Réglage sur l'AP moyenne des plis (ou du dernier pli seul si last_only) ; prédictions de validation au réglage
    choisi (moyenne de eval_seeds graines pour les modèles aléatoires)."""
    kind, mk, grid = TAB[name]; X = Xof(d, cols, kind); y = d.y.to_numpy()
    sc = {}
    for p in grid:
        sc[p] = [ap_(mk(p, 1).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1], y[va]) for tr, va, _ in masks]
    pick = lambda use: max(grid, key=lambda p: np.mean([sc[p][i] for i in use]))
    best = pick(range(len(masks))); best_last = pick([len(masks) - 1])
    ns = 1 if name.startswith('LR') else eval_seeds
    pred = lambda p: {v: np.mean([mk(p, s).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1] for s in range(100, 100 + ns)], 0)
                      for tr, va, v in masks}
    P = pred(best)
    return {'param': best, 'param_last_fold_only': best_last, 'grid': {str(k): [round(x, 4) for x in v] for k, v in sc.items()},
            'pred': P, 'pred_last_only': P if best_last == best else pred(best_last)}


# ---------------------------------------------------------------------------------------------------- fusion
def tune_fusion_multi(d, cols, masks, seeds=(1, 2), fixed=None):
    """RE.tune_fusion sur plusieurs plis : critère = AP moyenne (plis × graines) à chaque époque. Garde aussi le
    meilleur réglage selon le dernier pli seul (réglage « une version »). fixed = (cfg, hp) : seules les époques."""
    AF = RE.AF; y = d.y.to_numpy(); best = {'all': None, 'last': None}

    def evaluate(cands, hps):
        for c, hp in itertools.product(cands, hps):
            curves = [[RE.train(c, hp, d, cols, tr, [va], s)[0] for s in seeds] for tr, va, _ in masks]
            for ep in curves[0][0]:
                per = [np.mean([ap_(cv[ep][0], y[va]) for cv in curves[i]]) for i, (_, va, _) in enumerate(masks)]
                for key, v in (('all', np.mean(per)), ('last', per[-1])):
                    if np.isfinite(v) and (best[key] is None or v > best[key]['val_AP']):
                        best[key] = {'cfg': c, 'hp': hp, 'epochs': ep, 'val_AP': round(float(v), 4),
                                     'per_fold': [round(float(x), 4) for x in per],
                                     'pred': {m[2]: np.mean([cv[ep][0] for cv in curves[i]], 0) for i, m in enumerate(masks)}}
    if fixed:
        evaluate([fixed[0]], [fixed[1]])
    else:
        evaluate([{'fusion': 'adapt', 'l1': l1, 'tau': t} for l1 in (0.05, 0.1, 0.3) for t in (0.1, 0.5)], AF.HP_GRID)
        b = best['all']['cfg']; bl = best['last']['cfg']
        evaluate([{**b, 'l2': l2, 'align': 'pondere'} for l2 in (0.0, 0.05, 0.1)], AF.HP_GRID)
        if bl != b:
            evaluate([{**bl, 'l2': l2, 'align': 'pondere'} for l2 in (0.0, 0.05, 0.1)], AF.HP_GRID)
    return best


# ---------------------------------------------------------------------------------------------------- tâches
def save(name, res, preds=None):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f'{name}.json').write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    if preds:
        np.savez_compressed(OUT / f'{name}.npz', **preds)


def task_A(project, fusion=True):
    """Tâche A (+ LGBM3 et γ, tâche C) : réglage multi-versions de LR20, LR3, ET3, LGBM3 et de la fusion."""
    import torch; torch.set_num_threads(1); t0 = time.time()
    d0 = load(project); d, cols = represent(d0); masks = fold_masks(project, d)
    res = {'project': project, 'folds': [[tr, va] for tr, va in folds(project)],
           'n_val': {v: int(va.sum()) for _, va, v in masks}, 'models': {}}; preds = {}
    for _, va, v in masks:
        preds[f'y|{v}'] = d.y.to_numpy()[va]; preds[f'loc|{v}'] = d.loc_raw.to_numpy()[va]
        preds[f'strict|{v}'] = d.strict.to_numpy()[va]; preds[f'new|{v}'] = d.new_1.to_numpy()[va]
        preds[f'name|{v}'] = d.name.to_numpy()[va]
    for m in TAB:
        r = run_tab(m, d, cols, masks)
        res['models'][m] = {'param': str(r['param']), 'param_last_fold_only': str(r['param_last_fold_only']), 'grid': r['grid']}
        for tag, P in (('multi', r['pred']), ('last_only', r['pred_last_only'])):
            for v, p in P.items():
                preds[f'{m}|{tag}|{v}'] = p
        print(project, m, r['param'], round(time.time() - t0), 's', flush=True)
        save(f'A_{project}', res, preds)
    if fusion:
        b = tune_fusion_multi(d, cols, masks)
        for tag, key in (('multi', 'all'), ('last_only', 'last')):
            res['models'].setdefault('Fusion', {})[tag] = {k: v for k, v in b[key].items() if k != 'pred'}
            for v, p in b[key]['pred'].items():
                preds[f'Fusion|{tag}|{v}'] = p
        print(project, 'Fusion', res['models']['Fusion']['multi'], round(time.time() - t0), 's', flush=True)
    for _, va, v in masks:
        preds[f'y|{v}'] = d.y.to_numpy()[va]; preds[f'loc|{v}'] = d.loc_raw.to_numpy()[va]
        preds[f'strict|{v}'] = d.strict.to_numpy()[va]; preds[f'new|{v}'] = d.new_1.to_numpy()[va]
        preds[f'name|{v}'] = d.name.to_numpy()[va]
    res['seconds'] = round(time.time() - t0); save(f'A_{project}', res, preds)


def task_strict(project):
    """Tâche A, fenêtres strictes : LR et ET sur 20 métriques + variations (entrées du tableau RQ2), entraînés (a) sur
    la seule fenêtre stricte précédente ou (b) sur toutes les classes de toutes les versions antérieures ; évalués sur
    les classes de la fenêtre stricte de chaque version de validation."""
    d0 = load(project); d, cols = represent(d0); V = RE.VERS_OF[project]
    X = d[FEAT + [f'd1_{f}' for f in FEAT]].to_numpy(float); y = d.y.to_numpy(); st = d.strict.to_numpy() == 1
    res = {'project': project, 'models': {}}; preds = {}
    plans = {'all_earlier': [(d.version.isin(tr).to_numpy(), (d.version == va).to_numpy() & st, va) for tr, va in folds(project)]}
    one = []
    for tr, va in folds(project):
        pv = V[V.index(va) - 1]; trm = (d.version == pv).to_numpy() & st
        if trm.sum() and y[trm].min() != y[trm].max():
            one.append((trm, (d.version == va).to_numpy() & st, va))
    plans['one_release'] = one
    for plan, masks in plans.items():
        masks = [m for m in masks if m[1].sum() and y[m[1]].min() != y[m[1]].max()]
        if not masks:
            continue
        for name in ('LR', 'ET'):
            mk, grid = RE.CLF[name]
            sc = {p: [ap_(mk(p, 1).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1], y[va]) for tr, va, _ in masks] for p in grid}
            best = max(grid, key=lambda p: np.mean(sc[p])); ns = 1 if name == 'LR' else 5
            r = {}
            for tr, va, v in masks:
                p = np.mean([mk(best, s).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1] for s in range(100, 100 + ns)], 0)
                r[v] = {**metr(p, y[va], d.loc_raw.to_numpy()[va]), 'n_train': int(tr.sum()), 'n_val': int(va.sum())}
            r['mean'] = {k: float(np.mean([r[v][k] for v in r])) for k in ('AP', 'R@20', 'Popt')}
            res['models'][f'{name}|{plan}'] = {'param': best, 'metrics': r}
            print(project, name, plan, {v: round(x['AP'], 3) for v, x in r.items()}, flush=True)
    save(f'S_{project}', res)


def rhazi_scores(Xtr, ytr, Xq, N_list, ep_list, seed, D):
    import rhazi as R
    R.PAPER['D'] = D
    return R.train_and_score(Xtr, ytr, Xq, N_list, ep_list, seed)


def task_B(project, seeds=(1, 2)):
    """Rhazi sur toutes les classes : 20 métriques (D = 64) et entrées enrichies (vues S + E + G de R0, sans les
    variations entre versions ; D = 16, écart à l'article déjà documenté dans rhazi_full.py). Réglage de N et du nombre
    d'époques sur l'AP moyenne des plis (2 graines), comme les autres modèles."""
    import torch, rhazi as R; torch.set_num_threads(1); t0 = time.time()
    d0 = load(project); d, cols = represent(d0); masks = fold_masks(project, d); y = d.y.to_numpy()
    E_nodelta = [c for c in cols['E'] if not c.startswith(('d1_', 'd2_'))]
    variants = {'Rhazi20': (FEAT, 64), 'RhaziEnr': (cols['S'] + E_nodelta + cols['G'], 16)}
    res = {'project': project, 'models': {}, 'inputs': {k: len(v[0]) for k, v in variants.items()}}; preds = {}
    for name, (fc, D) in variants.items():
        X = d[fc].to_numpy(float); grid = {}
        for tr, va, v in masks:
            for s in seeds:
                cache = OUT / 'cache' / f'B_{project}_{name}_{v}_{s}.npz'
                if cache.exists():
                    sc = {tuple(int(x) for x in k.split('_')): z for k, z in np.load(cache).items()}
                else:
                    sc = {k: pv for k, (pv,) in rhazi_scores(X[tr], y[tr], [X[va]], R.N_GRID, R.EPOCH_GRID, s, D).items()}
                    cache.parent.mkdir(parents=True, exist_ok=True)
                    np.savez_compressed(cache, **{f'{k[0]}_{k[1]}': z for k, z in sc.items()})
                print(project, name, v, 'graine', s, round(time.time() - t0), 's', flush=True)
                for key, pv in sc.items():
                    grid.setdefault(key, {}).setdefault(v, []).append(pv)
        mean_ap = {k: np.mean([ap_(np.mean(g[v], 0), y[va]) for _, va, v in masks]) for k, g in grid.items()}
        best = max(mean_ap, key=mean_ap.get)
        res['models'][name] = {'N': best[0], 'epochs': best[1], 'D': D, 'val_AP_mean': round(float(mean_ap[best]), 4)}
        for _, va, v in masks:
            preds[f'{name}|{v}'] = np.mean(grid[best][v], 0)
        print(project, name, res['models'][name], round(time.time() - t0), 's', flush=True)
        save(f'B_{project}', res, preds)
    res['seconds'] = round(time.time() - t0); save(f'B_{project}', res, preds)


PAPER_SEEDS = [3, 28, 30, 35, 53, 61, 68, 77, 86]


def task_B2(project, test_size=0.2):
    """Découpage aléatoire (Rhazi et al. : découpage aléatoire dans une version, 9 graines ; la proportion n'est pas
    donnée dans l'article : 80/20 stratifié ici) contre découpage chronologique, sur la DERNIÈRE version de validation
    (Ant 1.6 — la version utilisée par l'article —, Camel 1.4), toutes les classes, 20 métriques.
      aléatoire : pour chaque graine, 80 % / 20 % stratifié ; N, époques (Rhazi) et C (LR) choisis sur une retenue
                  stratifiée de 25 % des 80 % (une seule retenue, pour le coût de calcul) ; évaluation sur les 20 %.
      chronologique : entraînement sur toutes les versions antérieures ; réglage sur le pli précédent seulement
                  (Ant 1.3–1.4 -> 1.5 ; Camel 1.0 -> 1.2), donc sans regarder la version évaluée ; évaluation sur toute la
                  version, Rhazi moyenné sur les 9 graines.
    Métriques : AP, F1 pondéré (seuil 0,5, comme l'article), R@20, Popt."""
    import torch, rhazi as R
    from sklearn.metrics import f1_score
    from sklearn.model_selection import StratifiedKFold, train_test_split
    torch.set_num_threads(1); t0 = time.time()
    d0 = load(project); d, cols = represent(d0); y = d.y.to_numpy(); X = d[FEAT].to_numpy(float); loc = d.loc_raw.to_numpy()
    F = folds(project); target = F[-1][1]; tg = (d.version == target).to_numpy()
    mkLR, gLR = RE.CLF['LR']
    wf1 = lambda p, yy: f1_score(yy, (p > 0.5).astype(int), average='weighted', zero_division=0)
    allm = lambda p, yy, ll: {**metr(p, yy, ll), 'wF1': wf1(p, yy)}
    res = {'project': project, 'release': target, 'random': {'Rhazi': [], 'LR': []}, 'chrono': {}}
    idx = np.where(tg)[0]
    old, _ = _load('B2', project)
    if old and old.get('random', {}).get('Rhazi'):
        res['random'] = {k: old['random'][k] for k in ('Rhazi', 'LR')}; print('reprise :', len(res['random']['Rhazi']), 'graines', flush=True)
    import os
    chrono_only = bool(os.environ.get('E6_CHRONO_ONLY'))
    for s in PAPER_SEEDS:
        if chrono_only or s in [r['seed'] for r in res['random']['Rhazi']]:
            continue
        itr, ite = train_test_split(idx, test_size=test_size, stratify=y[idx], random_state=s)
        a_, b_ = train_test_split(np.arange(len(itr)), test_size=0.25, stratify=y[itr], random_state=s); cv = [(a_, b_)]
        g = {}
        for a, b in cv:
            for key, (pv,) in rhazi_scores(X[itr[a]], y[itr[a]], [X[itr[b]]], R.N_GRID, R.EPOCH_GRID, s, 64).items():
                g.setdefault(key, []).append(ap_(pv, y[itr[b]]))
        bk = max(g, key=lambda k: np.mean(g[k]))
        p = rhazi_scores(X[itr], y[itr], [X[ite]], [bk[0]], [bk[1]], s, 64)[bk][0]
        res['random']['Rhazi'].append({**allm(p, y[ite], loc[ite]), 'N': bk[0], 'epochs': bk[1], 'seed': s})
        c = max(gLR, key=lambda c: np.mean([ap_(mkLR(c, 1).fit(X[itr[a]], y[itr[a]]).predict_proba(X[itr[b]])[:, 1], y[itr[b]]) for a, b in cv]))
        p = mkLR(c, 1).fit(X[itr], y[itr]).predict_proba(X[ite])[:, 1]
        res['random']['LR'].append({**allm(p, y[ite], loc[ite]), 'C': c, 'seed': s}); save(f'B2_{project}', res)
        print(project, 'random seed', s, res['random']['Rhazi'][-1]['AP'], res['random']['LR'][-1]['AP'], round(time.time() - t0), 's', flush=True)
    for k in ('Rhazi', 'LR') if not chrono_only else ():
        L = res['random'][k]
        res['random'][k + '_mean'] = {m: float(np.mean([r[m] for r in L])) for m in ('AP', 'wF1', 'R@20', 'Popt')}
        res['random'][k + '_sd'] = {m: float(np.std([r[m] for r in L], ddof=1)) for m in ('AP', 'wF1', 'R@20', 'Popt')}
    # chronologique : réglage sur les plis antérieurs à `target`
    tune = [(d.version.isin(tr).to_numpy(), (d.version == va).to_numpy()) for tr, va in F[:-1]]
    trm = d.version.isin(F[-1][0]).to_numpy()
    import os
    only = [int(x) for x in os.environ.get('E6_SEEDS', '').split(',') if x]
    cdir = OUT / 'cache'; cdir.mkdir(parents=True, exist_ok=True)
    g = {}
    for i, (a, b) in enumerate(tune):
        for s in (1, 2):
            cf = cdir / f'B2_{project}_tune_{i}_{s}.npz'
            if cf.exists():
                sc = {tuple(int(x) for x in k.split('_')): z for k, z in np.load(cf).items()}
            else:
                sc = {k: pv for k, (pv,) in rhazi_scores(X[a], y[a], [X[b]], R.N_GRID, R.EPOCH_GRID, s, 64).items()}
                np.savez_compressed(cf, **{f'{k[0]}_{k[1]}': z for k, z in sc.items()})
            for key, pv in sc.items():
                g.setdefault(key, []).append(ap_(pv, y[b]))
    bk = max(g, key=lambda k: np.mean(g[k])); ps = []
    for s in PAPER_SEEDS:
        cf = cdir / f'B2_{project}_chrono_{s}.npy'
        if not cf.exists() and (not only or s in only):
            np.save(cf, rhazi_scores(X[trm], y[trm], [X[tg]], [bk[0]], [bk[1]], s, 64)[bk][0])
            print(project, 'chrono graine', s, round(time.time() - t0), 's', flush=True)
        if cf.exists():
            ps.append(np.load(cf))
    if len(ps) < len(PAPER_SEEDS):
        print(project, 'chrono incomplet :', len(ps), '/', len(PAPER_SEEDS), flush=True)
        if not chrono_only:
            save(f'B2_{project}', res)
        return
    if chrono_only:
        print(project, 'chrono complet (relancer sans E6_CHRONO_ONLY pour assembler)', flush=True); return
    p = np.mean(ps, 0)
    res['chrono']['Rhazi'] = {**allm(p, y[tg], loc[tg]), 'N': bk[0], 'epochs': bk[1], 'tuned_on': [F[i][1] for i in range(len(F) - 1)]}
    c = max(gLR, key=lambda c: np.mean([ap_(mkLR(c, 1).fit(X[a], y[a]).predict_proba(X[b])[:, 1], y[b]) for a, b in tune]))
    p = mkLR(c, 1).fit(X[trm], y[trm]).predict_proba(X[tg])[:, 1]
    res['chrono']['LR'] = {**allm(p, y[tg], loc[tg]), 'C': c}
    res['n'] = int(tg.sum()); res['defective'] = int(y[tg].sum()); res['n_train_chrono'] = int(trm.sum())
    res['seconds'] = round(time.time() - t0); print(json.dumps(res['chrono'], default=float)); save(f'B2_{project}', res)


def task_D(project, fusion=True):
    """Ablation une par une : base R0, + prev_bug, + act30, + act90, + les trois. LR3, ET3, LGBM3 (réglage
    multi-plis complet) ; fusion en réglage allégé (cfg et hp de la tâche A, époques re-choisies)."""
    import torch; torch.set_num_threads(1); t0 = time.time()
    d0 = load(project); A = json.loads((OUT / f'A_{project}.json').read_text()) if fusion else None
    variants = {'base': (), '+prev_bug': ('prev_bug',), '+act30': ('act30',), '+act90': ('act90',),
                '+all': ('prev_bug', 'act30', 'act90')}
    res = {'project': project, 'variants': {}}; preds = {}
    oj, oz = _load('D', project)
    if oj and oz is not None:
        res, preds = oj, oz; print('reprise :', list(res['variants']), flush=True)
    for vn, add in variants.items():
        if vn in res['variants']:
            continue
        d, cols = represent(d0, add); masks = fold_masks(project, d); r = {}
        for m in ('LR3', 'ET3', 'LGBM3'):
            t = run_tab(m, d, cols, masks); r[m] = {'param': str(t['param'])}
            for v, p in t['pred'].items():
                preds[f'{vn}|{m}|{v}'] = p
        if fusion:
            fm = A['models']['Fusion']['multi']
            b = tune_fusion_multi(d, cols, masks, fixed=(fm['cfg'], fm['hp']))['all']
            r['Fusion'] = {'epochs': b['epochs'], 'val_AP': b['val_AP']}
            for v, p in b['pred'].items():
                preds[f'{vn}|Fusion|{v}'] = p
        res['variants'][vn] = r; print(project, vn, round(time.time() - t0), 's', flush=True); save(f'D_{project}', res, preds)
    for _, va, v in fold_masks(project, d0.assign()):
        preds[f'y|{v}'] = d0.y.to_numpy()[va]; preds[f'loc|{v}'] = d0.loc_raw.to_numpy()[va]
    res['seconds'] = round(time.time() - t0); save(f'D_{project}', res, preds)


def export_tabpfn(projects=('ant', 'camel')):
    """Entrées de LGBM3 / ET3 (vues S + E + G de R0) pour TabPFN sur Colab, sans la version de test, avec les plis."""
    out = OUT / 'tabpfn_inputs'; out.mkdir(parents=True, exist_ok=True)
    for p in projects:
        d0 = load(p); d, cols = represent(d0); X = d[cols['S'] + cols['E'] + cols['G']].copy()
        X[['project', 'name', 'version', 'y', 'loc_raw']] = d[['project', 'name', 'version', 'y', 'loc_raw']]
        X.to_csv(out / f'{p}.csv', index=False)
    (out / 'folds.json').write_text(json.dumps({p: folds(p) for p in projects}, indent=1)); print('->', out)


def import_tabpfn(path):
    """Scores TabPFN de validation calculés sur Colab -> ajoutés aux prédictions de la tâche A (modèle TabPFN3)."""
    s = pd.read_csv(path, dtype={'version': str})
    for p, g in s.groupby('project'):
        zf = OUT / f'A_{p}.npz'; Z = dict(np.load(zf, allow_pickle=True))
        for v, gv in g.groupby('version'):
            sc = dict(zip(gv.name, gv.score)); Z[f'TabPFN3|multi|{v}'] = np.array([sc[n] for n in Z[f'name|{v}']])
            print(p, v, 'TabPFN3 AP =', round(ap_(Z[f'TabPFN3|multi|{v}'], Z[f'y|{v}']), 3))
        np.savez_compressed(zf, **Z)


# ---------------------------------------------------------------------------------------------------- rapport
def _load(prefix, p):
    j, z = OUT / f'{prefix}_{p}.json', OUT / f'{prefix}_{p}.npz'
    return (json.loads(j.read_text()) if j.exists() else None), (dict(np.load(z, allow_pickle=True)) if z.exists() else None)


def summary_A(p, gamma=None):
    """{modèle: {schéma: {pli|mean: métriques}}} (toutes les classes et fenêtre stricte) depuis A_<p>.npz."""
    R, Z = _load('A', p)
    if Z is None:
        return None
    vs = [va for _, va in folds(p)]; out = {}
    for k in Z:
        if k.count('|') != 2 or k.split('|')[0] in ('y', 'loc', 'strict', 'new', 'name'):
            continue
        m, tag, v = k.split('|'); g = (gamma or {}).get(m, 1.0)
        for pop in ('all', 'strict'):
            msk = np.ones(len(Z[f'y|{v}']), bool) if pop == 'all' else Z[f'strict|{v}'] == 1
            yy = Z[f'y|{v}'][msk]
            if msk.sum() == 0 or yy.min() == yy.max():
                continue
            out.setdefault(m, {}).setdefault(tag, {}).setdefault(pop, {})[v] = metr(Z[k][msk], yy, Z[f'loc|{v}'][msk], g)
    for m in out:
        for tag in out[m]:
            for pop, r in out[m][tag].items():
                r['mean'] = {q: float(np.mean([r[v][q] for v in vs if v in r])) for q in ('AP', 'R@20', 'Popt')}
    return out


def gamma_grid(p, models):
    """Popt et R@20 moyens sur les plis pour chaque γ (réglage multi-plis), toutes les classes."""
    _, Z = _load('A', p); vs = [va for _, va in folds(p)]; res = {}
    for m in models:
        if f'{m}|multi|{vs[0]}' not in Z:
            continue
        for g in GAMMAS:
            r = [metr(Z[f'{m}|multi|{v}'], Z[f'y|{v}'], Z[f'loc|{v}'], g) for v in vs]
            res.setdefault(m, {})[g] = {q: float(np.mean([x[q] for x in r])) for q in ('R@20', 'Popt')}
    return res


def report(projects=('ant', 'camel')):
    f3 = lambda x: '—' if x is None else f'{x:.3f}'.replace('.', ',')
    sg = lambda x: '—' if x is None else f'{x:+.3f}'.replace('.', ',')
    md = ['# Retour du 17/12/2026 : tâches A à D (validation uniquement)', '',
          'Généré par `python etape6.py report`. Aucune version de test n\'a été lue (tests/test_etape6_leakage.py). '
          'Règles de choix fixées avant calcul (commit 5a1152a). Les valeurs sont celles des plis de validation au réglage '
          'choisi : elles servent à comparer les variantes entre elles, pas à annoncer une performance.', '']
    fold_txt = {p: ' ; '.join(f"{'–'.join([tr[0], tr[-1]]) if len(tr) > 1 else tr[0]} → {va}" for tr, va in folds(p)) for p in projects}
    allsum = {}
    # ---------------- A
    md += ['## Tâche A : réglage sur plusieurs versions', '',
           'Plis : ' + ' | '.join(f'{p} : {fold_txt[p]}' for p in projects) + '. Chaque pli entraîne sur toutes les '
           'versions antérieures. « Multi » : réglage sur l\'AP moyenne des deux plis ; « une version » : réglage sur le '
           'dernier pli seul (ancien protocole). Toutes les classes ; ordre d\'inspection p / LOC.', '']
    for p in projects:
        A = summary_A(p); R, _ = _load('A', p); allsum[p] = A
        if not A:
            continue
        vs = [va for _, va in folds(p)]
        md += [f'### {p}', '', '| Modèle | Réglage | Paramètre | ' + ' | '.join(f'AP {v}' for v in vs) +
               ' | AP moy. | R@20 moy. | Popt moy. | AP strict moy. |', '|---' * (7 + len(vs)) + '|']
        for m in ['LR20', 'LR3', 'ET3', 'LGBM3', 'Fusion', 'TabPFN3']:
            for tag in ('multi', 'last_only'):
                r = A.get(m, {}).get(tag)
                if not r:
                    continue
                par = (R['models'][m]['param'] if tag == 'multi' else R['models'][m]['param_last_fold_only']) if m in R['models'] and m != 'Fusion' else \
                      (f"ép. {R['models'][m][tag]['epochs']}, λ1 {R['models'][m][tag]['cfg'].get('l1')}, λ2 {R['models'][m][tag]['cfg'].get('l2')}" if m == 'Fusion' else '')
                a, s_ = r['all'], r.get('strict', {})
                md.append(f"| {m} | {'multi' if tag == 'multi' else 'une version'} | {par} | " + ' | '.join(f3(a[v]['AP']) if v in a else '—' for v in vs) +
                          f" | **{f3(a['mean']['AP'])}** | {f3(a['mean']['R@20'])} | {f3(a['mean']['Popt'])} | {f3(s_.get('mean', {}).get('AP'))} |")
        md.append('')
    # ---------------- strict
    md += ['### Fenêtres strictes : une version ou toutes les versions antérieures', '',
           'LR et ET sur 20 métriques + variations (entrées du tableau RQ2), évalués sur les classes de la fenêtre stricte '
           '(présentes dans les deux versions précédentes). « Une version » n\'existe que lorsque la version précédente a '
           'elle-même une fenêtre stricte (Ant 1.5 → 1.6).', '',
           '| Projet | Modèle | Entraînement | Plis | AP | R@20 | Popt |', '|---|---|---|---|---|---|---|']
    for p in projects:
        Sj, _ = _load('S', p)
        for k, r in (Sj or {}).get('models', {}).items():
            m, plan = k.split('|'); mt = r['metrics']
            md.append(f"| {p} | {m} | {'toutes antérieures' if plan == 'all_earlier' else 'une version'} | "
                      f"{', '.join(v for v in mt if v != 'mean')} | {f3(mt['mean']['AP'])} | {f3(mt['mean']['R@20'])} | {f3(mt['mean']['Popt'])} |")
    # ---------------- B
    md += ['', '## Tâche B : Rhazi et al. sur toutes les classes', '',
           'Rhazi 20 métriques (D = 64) et Rhazi enrichi (mêmes entrées que ET3 sans les variations entre versions ; D = 16). '
           'N et époques réglés sur l\'AP moyenne des plis ; mêmes plis et mêmes classes que la tâche A.', '',
           '| Projet | Modèle | Réglage | AP moy. | R@20 moy. | Popt moy. |', '|---|---|---|---|---|---|']
    for p in projects:
        Bj, Bz = _load('B', p); A = allsum.get(p) or {}
        _, Z = _load('A', p)
        if Bj and Z is not None:
            vs = [va for _, va in folds(p)]
            for m, info in Bj['models'].items():
                r = [metr(Bz[f'{m}|{v}'], Z[f'y|{v}'], Z[f'loc|{v}']) for v in vs if f'{m}|{v}' in Bz]
                mm = {q: float(np.mean([x[q] for x in r])) for q in ('AP', 'R@20', 'Popt')}
                md.append(f"| {p} | {m} ({Bj['inputs'][m]} var.) | N = {info['N']}, {info['epochs']} ép. | {f3(mm['AP'])} | {f3(mm['R@20'])} | {f3(mm['Popt'])} |")
        for m in ('LR20', 'LR3', 'ET3'):
            r = A.get(m, {}).get('multi', {}).get('all', {}).get('mean')
            if r:
                md.append(f"| {p} | {m} (tâche A) | multi | {f3(r['AP'])} | {f3(r['R@20'])} | {f3(r['Popt'])} |")
    md += ['', '### Découpage aléatoire (protocole de Rhazi et al.) contre découpage chronologique', '',
           'Même version évaluée : la dernière version de validation (Ant 1.6, celle de l\'article ; Camel 1.4). 20 métriques, '
           'toutes les classes. Aléatoire : 80/20 stratifié dans la version (proportion non donnée dans l\'article), 9 graines '
           'de l\'article, réglage sur une retenue stratifiée de 25 % des 80 %, moyenne ± écart-type. Chronologique : entraînement sur toutes les '
           'versions antérieures, réglage sur le pli précédent seulement, version entière évaluée. F1 pondéré au seuil 0,5.', '',
           '| Projet | Modèle | Découpage | AP | F1 pondéré | R@20 | Popt |', '|---|---|---|---|---|---|---|']
    for p in projects:
        B2, _ = _load('B2', p)
        if not B2:
            continue
        for m in ('Rhazi', 'LR'):
            mu, sd = B2['random'][m + '_mean'], B2['random'][m + '_sd']
            md.append(f"| {p} {B2['release']} | {m} | aléatoire | {f3(mu['AP'])} ± {f3(sd['AP'])} | {f3(mu['wF1'])} ± {f3(sd['wF1'])} | {f3(mu['R@20'])} | {f3(mu['Popt'])} |")
            c = B2['chrono'][m]
            md.append(f"| {p} {B2['release']} | {m} | chronologique | {f3(c['AP'])} | {f3(c['wF1'])} | {f3(c['R@20'])} | {f3(c['Popt'])} |")
    # ---------------- C
    md += ['', '## Tâche C : modèle tabulaire supplémentaire et exposant γ', '',
           'LightGBM (LGBM3) sur les entrées de ET3, réglé comme les autres (grille de 18 réglages) ; TabPFN : voir la ligne '
           'TabPFN3 si les scores Colab ont été importés. γ choisi par modèle sur le Popt moyen des plis.', '']
    chosen = {}
    for p in projects:
        G = gamma_grid(p, ['LR20', 'LR3', 'ET3', 'LGBM3', 'Fusion', 'TabPFN3'])
        if not G:
            continue
        md += [f'### {p} : Popt (R@20) moyen selon γ', '', '| Modèle | ' + ' | '.join(str(g).replace('.', ',') for g in GAMMAS) + ' | γ choisi |',
               '|---' * (len(GAMMAS) + 2) + '|']
        for m, r in G.items():
            gb = max(GAMMAS, key=lambda g: r[g]['Popt']); chosen.setdefault(p, {})[m] = gb
            md.append(f'| {m} | ' + ' | '.join(f"{f3(r[g]['Popt'])} ({f3(r[g]['R@20'])})" for g in GAMMAS) + f' | **{str(gb).replace(".", ",")}** |')
        md.append('')
    # ---------------- D
    md += ['## Tâche D : label de la version précédente et activité récente', '',
           'Ajouts à la vue évolutive des entrées R0, un groupe à la fois. prev_bug = label de la classe dans la version '
           'précédente ; act30 / act90 = commits et lignes modifiées dans les 30 / 90 jours avant la sortie. Moyenne des plis, '
           'écart à la base entre parenthèses. Fusion : réglage allégé (cfg et hp de la tâche A, époques re-choisies).', '']
    for p in projects:
        Dj, Dz = _load('D', p)
        if not Dj:
            continue
        vs = [va for _, va in folds(p)]
        models = [m for m in ('LR3', 'ET3', 'LGBM3', 'Fusion') if m in Dj['variants']['base']]
        md += [f'### {p}', '', '| Variante | ' + ' | '.join(f'{m} AP / R@20 / Popt' for m in models) + ' |', '|---' * (len(models) + 1) + '|']
        base = {}
        for vn in Dj['variants']:
            cells = []
            for m in models:
                r = [metr(Dz[f'{vn}|{m}|{v}'], Dz[f'y|{v}'], Dz[f'loc|{v}']) for v in vs if f'{vn}|{m}|{v}' in Dz]
                if not r:
                    cells.append('—'); continue
                mm = {q: float(np.mean([x[q] for x in r])) for q in ('AP', 'R@20', 'Popt')}
                if vn == 'base':
                    base[m] = mm; cells.append(' / '.join(f3(mm[q]) for q in ('AP', 'R@20', 'Popt')))
                else:
                    cells.append(' / '.join(f'{f3(mm[q])} ({sg(mm[q] - base[m][q])})' for q in ('AP', 'R@20', 'Popt')))
            md.append(f'| {vn} | ' + ' | '.join(cells) + ' |')
        md.append('')
    (OUT / 'gamma_chosen.json').write_text(json.dumps(chosen, indent=1))
    (ROOT / 'ETAPE6_VALIDATION.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


def latex(projects=('ant', 'camel'), dest=ROOT.parent / 'rapport' / 'rapport_ieee' / 'tab_etape6.tex'):
    """Tableaux LaTeX de la section « Deuxième relecture » du rapport, générés depuis results/etape6/."""
    f3 = lambda x: '--' if x is None else f'{x:.3f}'.replace('.', '{,}')
    sg = lambda x: f'{x:+.3f}'.replace('.', '{,}')
    L = []
    A = {p: summary_A(p) for p in projects}
    vs = {p: [va for _, va in folds(p)] for p in projects}
    models = [m for m in ('LR20', 'LR3', 'ET3', 'LGBM3', 'TabPFN3', 'Fusion') if all(m in (A[p] or {}) for p in projects)]
    L += [r'\begin{table*}[!t]\centering\caption{Tâche A : réglage sur deux plis de validation (toutes les classes, ordre $p/\mathrm{LOC}$). '
          r'AP par pli, puis moyennes des plis. Valeurs de validation, au réglage choisi sur ces mêmes plis.}\label{tab:e6A}',
          r'\begin{tabular}{l' + 'c' * (sum(len(vs[p]) + 3 for p in projects)) + '}', r'\toprule']
    L.append(' & ' + ' & '.join(rf'\multicolumn{{{len(vs[p]) + 3}}}{{c}}{{{p.capitalize()}}}' for p in projects) + r' \\')
    L.append('Modèle & ' + ' & '.join(' & '.join([f'AP {v}' for v in vs[p]] + ['AP moy.', 'R@20', 'Popt']) for p in projects) + r' \\ \midrule')
    for m in models:
        cells = []
        for p in projects:
            a = A[p][m]['multi']['all']
            cells += [f3(a[v]['AP']) for v in vs[p]] + [f3(a['mean'][q]) for q in ('AP', 'R@20', 'Popt')]
        L.append(f'{m} & ' + ' & '.join(cells) + r' \\')
    L += [r'\bottomrule\end{tabular}\end{table*}', '']
    # strict
    L += [r'\begin{table}[!t]\centering\caption{Tâche A, fenêtres strictes : entraînement sur la seule fenêtre précédente ou sur '
          r'toutes les versions antérieures (20 métriques + variations), comparés sur le même pli : Ant 1.6 (sur Camel, seul l’entraînement sur toutes les versions antérieures existe).}\label{tab:e6S}',
          r'\begin{tabular}{llcccc}\toprule Projet & Modèle & Entraînement & AP & R@20 & Popt \\ \midrule']
    for p in projects:
        Sj, _ = _load('S', p)
        mods = (Sj or {}).get('models', {})
        common = None                                    # même pli pour les deux entraînements quand « une version » existe
        if 'LR|one_release' in mods:
            common = [v for v in mods['LR|one_release']['metrics'] if v != 'mean']
        for k, r in mods.items():
            m, plan = k.split('|'); fv = common or [v for v in r['metrics'] if v != 'mean']
            mt = {q: float(np.mean([r['metrics'][v][q] for v in fv])) for q in ('AP', 'R@20', 'Popt')}
            pl = 'toutes ant.' if plan == 'all_earlier' else 'une version'
            L.append(f"{p.capitalize()} & {m} & {pl} ({', '.join(fv)}) & {f3(mt['AP'])} & {f3(mt['R@20'])} & {f3(mt['Popt'])} \\\\")
    L += [r'\bottomrule\end{tabular}\end{table}', '']
    # B
    L += [r'\begin{table}[!t]\centering\caption{Tâche B : Rhazi et al. sur toutes les classes, mêmes plis que la tâche A (moyennes des plis).}\label{tab:e6B}',
          r'\begin{tabular}{l' + 'ccc' * len(projects) + '}\\toprule',
          ' & ' + ' & '.join(rf'\multicolumn{{3}}{{c}}{{{p.capitalize()}}}' for p in projects) + r' \\',
          'Modèle & ' + ' & '.join(['AP & R@20 & Popt'] * len(projects)) + r' \\ \midrule']
    rows = {}
    for p in projects:
        Bj, Bz = _load('B', p); _, Z = _load('A', p)
        for m in ('Rhazi20', 'RhaziEnr'):
            if Bj and m in Bj['models']:
                r = [metr(Bz[f'{m}|{v}'], Z[f'y|{v}'], Z[f'loc|{v}']) for v in vs[p]]
                rows.setdefault(m, {})[p] = {q: float(np.mean([x[q] for x in r])) for q in ('AP', 'R@20', 'Popt')}
        for m in ('LR20', 'LR3', 'ET3'):
            rows.setdefault(m, {})[p] = A[p][m]['multi']['all']['mean']
    lab = {'Rhazi20': 'Rhazi, 20 métriques', 'RhaziEnr': 'Rhazi, enrichi', 'LR20': 'LR, 20 métriques', 'LR3': 'LR, trois vues', 'ET3': 'ET3'}
    for m, r in rows.items():
        L.append(lab[m] + ' & ' + ' & '.join(' & '.join(f3(r.get(p, {}).get(q)) for q in ('AP', 'R@20', 'Popt')) for p in projects) + r' \\')
    L += [r'\bottomrule\end{tabular}\end{table}', '']
    # B2
    L += [r'\begin{table}[!t]\centering\caption{Tâche B : découpage aléatoire (80/20 dans la version, 9 graines, moyenne $\pm$ écart-type) '
          r'contre découpage chronologique (toutes les versions antérieures), sur la même version de validation, 20 métriques.}\label{tab:e6B2}',
          r'\begin{tabular}{lllcc}\toprule Version & Modèle & Découpage & AP & F1 pondéré \\ \midrule']
    for p in projects:
        B2, _ = _load('B2', p)
        if not B2:
            continue
        for m in ('Rhazi', 'LR'):
            mu, sd, c = B2['random'][m + '_mean'], B2['random'][m + '_sd'], B2['chrono'][m]
            L.append(f"{p.capitalize()} {B2['release']} & {m} & aléatoire & {f3(mu['AP'])} $\\pm$ {f3(sd['AP'])} & {f3(mu['wF1'])} $\\pm$ {f3(sd['wF1'])} \\\\")
            L.append(f"{p.capitalize()} {B2['release']} & {m} & chronologique & {f3(c['AP'])} & {f3(c['wF1'])} \\\\")
    L += [r'\bottomrule\end{tabular}\end{table}', '']
    # C
    G = {p: gamma_grid(p, models) for p in projects}
    L += [r'\begin{table}[!t]\centering\caption{Tâche C : exposant $\gamma$ de l’ordre $p/\mathrm{LOC}^\gamma$, choisi sur le Popt moyen des plis. '
          r'Popt à $\gamma=1$ puis au $\gamma$ choisi.}\label{tab:e6C}',
          r'\begin{tabular}{l' + 'ccc' * len(projects) + '}\\toprule',
          ' & ' + ' & '.join(rf'\multicolumn{{3}}{{c}}{{{p.capitalize()}}}' for p in projects) + r' \\',
          'Modèle & ' + ' & '.join([r'$\gamma$ & Popt$_{1}$ & Popt$_\gamma$'] * len(projects)) + r' \\ \midrule']
    for m in models:
        cells = []
        for p in projects:
            r = G[p][m]; gb = max(GAMMAS, key=lambda g: r[g]['Popt'])
            cells += [str(gb).replace('.', '{,}'), f3(r[1]['Popt']), f3(r[gb]['Popt'])]
        L.append(f'{m} & ' + ' & '.join(cells) + r' \\')
    L += [r'\bottomrule\end{tabular}\end{table}', '']
    # D
    L += [r'\begin{table*}[!t]\centering\caption{Tâche D : ajouts à la vue évolutive, un groupe à la fois. AP moyenne des plis '
          r'(écart à la base). R@20 et Popt dans \code{ETAPE6\_VALIDATION.md}.}\label{tab:e6D}']
    Dd = {p: _load('D', p) for p in projects}
    dm = [m for m in ('LR3', 'ET3', 'LGBM3', 'Fusion') if all(Dd[p][0] and m in Dd[p][0]['variants']['base'] for p in projects)]
    L += [r'\begin{tabular}{l' + 'c' * (len(dm) * len(projects)) + '}\\toprule',
          ' & ' + ' & '.join(rf'\multicolumn{{{len(dm)}}}{{c}}{{{p.capitalize()}}}' for p in projects) + r' \\',
          'Variante & ' + ' & '.join(dm * len(projects)) + r' \\ \midrule']
    lab = {'base': 'Base (R0)', '+prev_bug': '+ label précédent', '+act30': '+ activité 30 j', '+act90': '+ activité 90 j', '+all': '+ les trois'}
    for vn in lab:
        cells = []
        for p in projects:
            Dj, Dz = Dd[p]
            for m in dm:
                ap = float(np.mean([ap_(Dz[f'{vn}|{m}|{v}'], Dz[f'y|{v}']) for v in vs[p]]))
                b = float(np.mean([ap_(Dz[f'base|{m}|{v}'], Dz[f'y|{v}']) for v in vs[p]]))
                cells.append(f3(ap) if vn == 'base' else f'{f3(ap)} ({sg(ap - b)})')
        L.append(lab[vn] + ' & ' + ' & '.join(cells) + r' \\')
    L += [r'\bottomrule\end{tabular}\end{table*}', '']
    import re
    txt = '\n'.join(L)
    txt = re.sub(r'(\\begin\{table\}\[!t\].*?)(\\begin\{tabular\}.*?\\end\{tabular\})',
                 lambda m: m.group(1) + r'\resizebox{\columnwidth}{!}{' + m.group(2) + '}', txt, flags=re.S)
    txt = re.sub(r'(\\begin\{table\*\}\[!t\][^\n]*\n)(\\begin\{tabular\}.*?\\end\{tabular\})',
                 lambda m: m.group(1) + r'\resizebox{\textwidth}{!}{' + m.group(2) + '}', txt, flags=re.S)
    dest.write_text('% Généré par python etape6.py latex -- ne pas modifier à la main\n' + txt + '\n', encoding='utf-8')
    print('->', dest)


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('task'); a.add_argument('--project', default='ant')
    a.add_argument('--no-fusion', action='store_true'); a.add_argument('--file'); a = a.parse_args()
    {'A': lambda: task_A(a.project, not a.no_fusion), 'strict': lambda: task_strict(a.project), 'B': lambda: task_B(a.project),
     'B2': lambda: task_B2(a.project), 'D': lambda: task_D(a.project, not a.no_fusion),
     'export-tabpfn': lambda: export_tabpfn(), 'import-tabpfn': lambda: import_tabpfn(a.file),
     'report': lambda: report(), 'latex': lambda: latex()}[a.task]()

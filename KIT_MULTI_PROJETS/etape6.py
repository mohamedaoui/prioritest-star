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

OUT = ROOT / 'results' / 'etape6'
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
    import torch, rhazi as R; torch.set_num_threads(2); t0 = time.time()
    d0 = load(project); d, cols = represent(d0); masks = fold_masks(project, d); y = d.y.to_numpy()
    E_nodelta = [c for c in cols['E'] if not c.startswith(('d1_', 'd2_'))]
    variants = {'Rhazi20': (FEAT, 64), 'RhaziEnr': (cols['S'] + E_nodelta + cols['G'], 16)}
    res = {'project': project, 'models': {}, 'inputs': {k: len(v[0]) for k, v in variants.items()}}; preds = {}
    for name, (fc, D) in variants.items():
        X = d[fc].to_numpy(float); grid = {}
        for tr, va, v in masks:
            for s in seeds:
                for key, (pv,) in rhazi_scores(X[tr], y[tr], [X[va]], R.N_GRID, R.EPOCH_GRID, s, D).items():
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
      aléatoire : pour chaque graine, 80 % / 20 % stratifié ; N, époques (Rhazi) et C (LR) choisis par 3 plis stratifiés
                  dans les 80 % ; évaluation sur les 20 %.
      chronologique : entraînement sur toutes les versions antérieures ; réglage sur le pli précédent seulement
                  (Ant 1.3–1.4 -> 1.5 ; Camel 1.0 -> 1.2), donc sans regarder la version évaluée ; évaluation sur toute la
                  version, Rhazi moyenné sur les 9 graines.
    Métriques : AP, F1 pondéré (seuil 0,5, comme l'article), R@20, Popt."""
    import torch, rhazi as R
    from sklearn.metrics import f1_score
    from sklearn.model_selection import StratifiedKFold, train_test_split
    torch.set_num_threads(2); t0 = time.time()
    d0 = load(project); d, cols = represent(d0); y = d.y.to_numpy(); X = d[FEAT].to_numpy(float); loc = d.loc_raw.to_numpy()
    F = folds(project); target = F[-1][1]; tg = (d.version == target).to_numpy()
    mkLR, gLR = RE.CLF['LR']
    wf1 = lambda p, yy: f1_score(yy, (p > 0.5).astype(int), average='weighted', zero_division=0)
    allm = lambda p, yy, ll: {**metr(p, yy, ll), 'wF1': wf1(p, yy)}
    res = {'project': project, 'release': target, 'random': {'Rhazi': [], 'LR': []}, 'chrono': {}}
    idx = np.where(tg)[0]
    for s in PAPER_SEEDS:
        itr, ite = train_test_split(idx, test_size=test_size, stratify=y[idx], random_state=s)
        cv = list(StratifiedKFold(3, shuffle=True, random_state=s).split(itr, y[itr]))
        g = {}
        for a, b in cv:
            for key, (pv,) in rhazi_scores(X[itr[a]], y[itr[a]], [X[itr[b]]], R.N_GRID, R.EPOCH_GRID, s, 64).items():
                g.setdefault(key, []).append(ap_(pv, y[itr[b]]))
        bk = max(g, key=lambda k: np.mean(g[k]))
        p = rhazi_scores(X[itr], y[itr], [X[ite]], [bk[0]], [bk[1]], s, 64)[bk][0]
        res['random']['Rhazi'].append({**allm(p, y[ite], loc[ite]), 'N': bk[0], 'epochs': bk[1]})
        c = max(gLR, key=lambda c: np.mean([ap_(mkLR(c, 1).fit(X[itr[a]], y[itr[a]]).predict_proba(X[itr[b]])[:, 1], y[itr[b]]) for a, b in cv]))
        p = mkLR(c, 1).fit(X[itr], y[itr]).predict_proba(X[ite])[:, 1]
        res['random']['LR'].append({**allm(p, y[ite], loc[ite]), 'C': c})
        print(project, 'random seed', s, res['random']['Rhazi'][-1]['AP'], res['random']['LR'][-1]['AP'], round(time.time() - t0), 's', flush=True)
    for k in ('Rhazi', 'LR'):
        L = res['random'][k]
        res['random'][k + '_mean'] = {m: float(np.mean([r[m] for r in L])) for m in ('AP', 'wF1', 'R@20', 'Popt')}
        res['random'][k + '_sd'] = {m: float(np.std([r[m] for r in L], ddof=1)) for m in ('AP', 'wF1', 'R@20', 'Popt')}
    # chronologique : réglage sur les plis antérieurs à `target`
    tune = [(d.version.isin(tr).to_numpy(), (d.version == va).to_numpy()) for tr, va in F[:-1]]
    trm = d.version.isin(F[-1][0]).to_numpy()
    g = {}
    for a, b in tune:
        for s in (1, 2):
            for key, (pv,) in rhazi_scores(X[a], y[a], [X[b]], R.N_GRID, R.EPOCH_GRID, s, 64).items():
                g.setdefault(key, []).append(ap_(pv, y[b]))
    bk = max(g, key=lambda k: np.mean(g[k]))
    p = np.mean([rhazi_scores(X[trm], y[trm], [X[tg]], [bk[0]], [bk[1]], s, 64)[bk][0] for s in PAPER_SEEDS], 0)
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
    for vn, add in variants.items():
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


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('task'); a.add_argument('--project', default='ant')
    a.add_argument('--no-fusion', action='store_true'); a = a.parse_args()
    {'A': lambda: task_A(a.project, not a.no_fusion), 'strict': lambda: task_strict(a.project), 'B': lambda: task_B(a.project),
     'B2': lambda: task_B2(a.project), 'D': lambda: task_D(a.project, not a.no_fusion),
     'export-tabpfn': lambda: export_tabpfn()}[a.task]()

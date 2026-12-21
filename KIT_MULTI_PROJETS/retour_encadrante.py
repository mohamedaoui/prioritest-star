"""Retour de l'encadrante (11/12/2026) : améliorations par l'information, pas par l'architecture.

Chaque configuration s'applique À LA FOIS à la fusion à trois vues (variante de l'étape 5) et aux références (LR,
ExtraTrees, Random Forest sur les mêmes entrées concaténées). Tous les choix se font sur la validation.

Configurations (cumulatives, dans l'ordre de la lettre) :
  R0      entrées des étapes 4-5 (métriques en log signé, Git en comptes log1p, graphe d'imports ; co-modification
          dans la vue évolutive), avec les variables Git recalculées (data_csv/git2 : date de sortie fiable, commits
          postérieurs à la sortie d'Ant 1.7 exclus, commits de masse exclus) ;
  P1      normalisation par version : chaque variable continue -> rang percentile dans SA version ; Git en taux
          (commits / jours de la fenêtre, lignes ajoutées et supprimées / LOC de la classe) ;
  P1+P2   + classes nouvelles : âge de la classe en jours, commits depuis sa création, commits antérieurs de
          l'auteur principal dans le projet, part de corrections dans ces commits (vue évolutive) ;
  P1+P2+P3-{imp,cc,both}  vue relationnelle : imports seuls (descripteurs de l'étape 3c), co-modification seule
          (nombre de voisins, degré pondéré, part des voisins défectueux dans la version précédente — labels connus à
          la date de prédiction), ou les deux. Dans les variantes P3, la co-modification quitte la vue évolutive.
  +S4     entraînement complété par les autres projets de développement avec un indicateur de projet, en ne
          gardant que leurs versions SORTIES AVANT la version de test (pas de données du futur).
  +Poisson  tête « densité » : perte de Poisson sur le nombre de bugs avec log(LOC) en décalage ; score = λ·LOC.

Mesures : AP, rappel à 10/20/30 % des LOC (tri par score / LOC, LOC réellement consommées rapportées), Popt ;
AP et rappel séparés classes nouvelles / existantes ; écarts appariés (bootstrap) contre R0 et contre ET.
Références d'effort (S6) : ManualUp (tri par taille croissante), CBS+ (classes prédites défectueuses d'abord, puis
p / LOC décroissant), EALR (régression linéaire de bugs / LOC, tri par valeur prédite) ; LR AutoSpearman (S5).

Usage :
  python retour_encadrante.py --project ant [--configs R0 P1 ...]   -> results/retour/<projet>.npz + .json
  python retour_encadrante.py --report                               -> RETOUR_ENCADRANTE.md
"""
import argparse, itertools, json, sys, time, warnings
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.stats import spearmanr
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
warnings.filterwarnings("ignore")
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
import adaptive_fusion as AF  # noqa: E402
from tcn_vs_deltas import CLF  # noqa: E402
from git_features import FAMILIES  # noqa: E402
import stats as S  # noqa: E402

VERS_OF = {'ant': ['1.3', '1.4', '1.5', '1.6', '1.7'], 'camel': ['1.0', '1.2', '1.4', '1.6'],
           'xalan': ['2.4', '2.5', '2.6', '2.7'], 'xerces': ['1.1', '1.2', '1.3', '1.4.4'], 'poi': ['1.5', '2.0', '2.5', '3.0'],
           'synapse': ['1.0', '1.1', '1.2'], 'velocity': ['1.4', '1.5', '1.6'], 'log4j': ['1.0', '1.1', '1.2']}
DEV = ['ant', 'camel']
FEAT = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'lcom3', 'loc', 'dam', 'moa', 'mfa', 'cam', 'ic', 'cbm',
        'amc', 'max_cc', 'avg_cc']
GIT_ACT = FAMILIES['activite']; GIT_CC = FAMILIES['comodif']
GIT_DEV = ['authors', 'authors_all']
NEWF = ['first_commit_days', 'commits_since_creation', 'owner_prior_commits', 'owner_fix_share']
RATES = ['commits_rate', 'fix_rate', 'added_per_loc', 'deleted_per_loc']
CCG = ['cc_nb', 'cc_wdeg', 'cc_prevbug', 'cc_prevcov']
IMPG = ['deg_in', 'deg_out', 'isolated'] + [f'nb_{f}' for f in FEAT]
BINARY = {'new_1', 'new_2', 'matched', 'isolated', 'has_fix'}
CONFIGS = ['R0', 'P1', 'P1+P2', 'P1+P2+P3-imp', 'P1+P2+P3-cc', 'P1+P2+P3-both']
import os
OUT = ROOT / 'results' / os.environ.get('RETOUR_OUT', 'retour')
slog = lambda a: np.sign(a) * np.log1p(np.abs(a))
ap_ = lambda p, y: S.metric_fn('AP')(p, y, None)


# ------------------------------------------------------------------------------------------------------------ données
def table(project):
    """Toutes les colonnes brutes d'un projet (une ligne par classe et par version)."""
    V = VERS_OF[project]; fr = []
    for v in V:
        x = pd.read_csv(ROOT / 'data_csv' / project / f'{project}-{v}.csv'); x['version'] = v; fr.append(x)
    d = pd.concat(fr, ignore_index=True).drop_duplicates(['name', 'version']).reset_index(drop=True)
    d['y'] = (d['bug'] > 0).astype(int); d['loc_raw'] = d['loc'].astype(float); d['project'] = project
    one = d.set_index(['name', 'version'])
    for lag in (1, 2):
        prev = [V[V.index(v) - lag] if V.index(v) >= lag else None for v in d.version]
        keys = list(zip(d.name, prev)); ok = np.array([k in one.index for k in keys])
        P = np.zeros((len(d), len(FEAT))); P[ok] = one.loc[[k for k, o in zip(keys, ok) if o], FEAT].to_numpy(float)
        d[f'new_{lag}'] = (~ok).astype(int)
        if lag == 1:
            P1, ok1 = P, ok; d[[f'd1_{f}' for f in FEAT]] = np.where(ok[:, None], slog(d[FEAT].to_numpy(float)) - slog(P), 0)
        else:
            d[[f'd2_{f}' for f in FEAT]] = np.where((ok & ok1)[:, None], slog(P1) - slog(P), 0)
    g = pd.read_csv(ROOT / 'data_csv' / 'git2' / f'{project}.csv', dtype={'version': str})
    d = d.merge(g, on=['name', 'version'], how='left')
    gnum = [c for c in g.columns if c not in ('name', 'version', 'release_date')]
    d[gnum] = d[gnum].fillna(0)
    d['commits_rate'] = d['commits_w'] / d['window_days'].clip(lower=1)
    d['fix_rate'] = d['fix_w'] / d['window_days'].clip(lower=1)
    d['added_per_loc'] = d['added_w'] / d['loc_raw'].clip(lower=1); d['deleted_per_loc'] = d['deleted_w'] / d['loc_raw'].clip(lower=1)
    # graphe d'imports (étape 3c)
    gi = pd.read_csv(ROOT / 'data_csv' / 'graph' / f'{project}.csv', dtype={'version': str})
    d['row_id'] = range(len(d)); nb = np.zeros((len(d), len(FEAT))); ind = np.zeros(len(d)); outd = np.zeros(len(d))
    XS = slog(d[FEAT].to_numpy(float))
    for v, dv in d.groupby('version'):
        idx = dict(zip(dv['name'], dv['row_id'])); gv = gi[gi.version == v]
        for s, t in zip(gv.source, gv.target):
            if s in idx and t in idx:
                outd[idx[s]] += 1; ind[idx[t]] += 1; nb[idx[s]] += XS[idx[t]]
    nb /= np.maximum(outd, 1)[:, None]
    d[[f'nb_{f}' for f in FEAT]] = nb; d['deg_in'] = ind; d['deg_out'] = outd; d['isolated'] = ((ind + outd) == 0).astype(int)
    # graphe de co-modification (P3) : voisins, degré pondéré, part des voisins défectueux dans la version précédente
    gc = pd.read_csv(ROOT / 'data_csv' / 'cochange' / f'{project}.csv', dtype={'version': str})
    lab = {(n, v): y for n, v, y in zip(d.name, d.version, d.y)}
    cc = {k: np.zeros(len(d)) for k in CCG}
    for v, dv in d.groupby('version'):
        idx = dict(zip(dv['name'], dv['row_id'])); pv = V[V.index(v) - 1] if V.index(v) else None
        nbrs = {i: [] for i in dv['row_id']}
        for s, t, w in zip(*[gc.loc[gc.version == v, c] for c in ('source', 'target', 'weight')]):
            if s in idx and t in idx:
                nbrs[idx[s]].append((t, w)); nbrs[idx[t]].append((s, w))
        for i, L in nbrs.items():
            cc['cc_nb'][i] = len(L); cc['cc_wdeg'][i] = sum(w for _, w in L)
            known = [lab[(n, pv)] for n, _ in L if pv and (n, pv) in lab]
            cc['cc_prevbug'][i] = np.mean(known) if known else 0; cc['cc_prevcov'][i] = len(known) / len(L) if L else 0
    for k, v in cc.items():
        d[k] = v
    return d


def represent(d, cfg):
    """Colonnes des trois vues pour une configuration ; renvoie (table transformée, vues)."""
    d = d.copy(); P1 = cfg != 'R0'
    VAR = [f'd1_{f}' for f in FEAT] + [f'd2_{f}' for f in FEAT]
    git_e = (GIT_ACT if not P1 else [c for c in GIT_ACT if c not in ('commits', 'added', 'deleted')] + RATES) + GIT_DEV
    P3 = '+P3' in cfg
    E = VAR + ['new_1', 'new_2'] + git_e + ([] if P3 else GIT_CC) + (NEWF if 'P2' in cfg else [])
    G = {'imp': IMPG, 'cc': CCG + ['cc_strong'], 'both': IMPG + CCG + ['cc_strong']}[cfg.split('-')[-1]] if P3 else IMPG
    cont = [c for c in dict.fromkeys(FEAT + E + G) if c not in BINARY]
    if P1:      # rang dans la version ramené à [0, 1] par (r - 1) / (n - 1), égalités au rang moyen.
        # Une valeur absente (pas de version précédente pour les variations, pas d'historique Git) n'est pas classée :
        # elle reçoit la valeur neutre 0,5, comme une colonne constante dans sa version. (Avec rank(pct=True), une colonne
        # constante vaudrait 0,5 + 1/(2n) : un signal parasite qui dépend de la taille de la version.)
        m = d[cont].astype(float).copy()
        d1 = [c for c in cont if c.startswith('d1_')]; d2 = [c for c in cont if c.startswith('d2_')]
        m.loc[d['new_1'] == 1, d1] = np.nan; m.loc[(d['new_1'] == 1) | (d['new_2'] == 1), d2] = np.nan
        gitc = [c for c in cont if c not in FEAT and not c.startswith(('d1_', 'd2_', 'nb_', 'deg_', 'cc_nb', 'cc_wdeg', 'cc_prev', 'cc_strong'))]
        m.loc[d['matched'] == 0, gitc] = np.nan
        g = m.groupby([d['project'], d['version']])
        r, n = g.rank(method='average'), g.transform('count')
        d[cont] = ((r - 1) / (n - 1).where(n > 1)).fillna(0.5)
    else:       # étapes 4-5 : log signé des métriques, log1p des comptes Git et des degrés
        d[FEAT] = slog(d[FEAT].astype(float))
        for c in cont:
            if c not in FEAT and not c.startswith(('d1_', 'd2_', 'nb_')) and c not in ('owner_share', 'author_entropy', 'owner_fix_share', 'cc_prevbug', 'cc_prevcov'):
                d[c] = np.log1p(d[c].clip(lower=0))
    d['m_E'] = ((d['new_1'] == 0) | (d['matched'] > 0)).astype(float)
    d['m_G'] = d['matched'].gt(0).astype(float)
    d['n_hist'] = 2 - d['new_1'] - d['new_2']
    cols = {'S': FEAT + [c for c in d.columns if c.startswith('proj_')], 'E': E, 'G': G,
            'IND': ['n_hist', 'matched', 'm_E', 'm_G'] + (['deg_in', 'deg_out', 'isolated'] if 'deg_in' in G else ['cc_nb', 'cc_wdeg'])}
    return d, cols


def splits(project, d, extra):
    """Lignes d'entraînement / validation / réentraînement / test. extra : autres projets de développement, versions
    sorties avant la version de test seulement, avec un indicateur de projet."""
    V = VERS_OF[project]; TR, VA, TE = V[:-2], V[-2], V[-1]
    own = d.project == project
    tr, va, te, fit = own & d.version.isin(TR), own & (d.version == VA), own & (d.version == TE), own & d.version.isin(TR + [VA])
    if extra:
        rd = d.groupby(['project', 'version'])['release_date'].first()
        t_va, t_te = rd[(project, VA)], rd[(project, TE)]
        oth = ~own & (d.apply(lambda r: rd[(r.project, r.version)], axis=1) < t_va)
        tr, fit = tr | oth, fit | (~own & (d.apply(lambda r: rd[(r.project, r.version)], axis=1) < t_te))
    return tr, va, te, fit


# ------------------------------------------------------------------------------------------------------------ modèles
def train(cfg, hp, d, cols, tr, ev_list, seed, epochs=None):
    """AF.train, avec en plus une tête « densité » (Poisson, décalage log(LOC)) si cfg['head'] == 'poisson'."""
    if cfg.get('head') != 'poisson':
        return AF.train(cfg, hp, d, cols, tr, ev_list, seed, epochs)
    torch.manual_seed(seed); np.random.seed(seed)
    Xt, Mt, st = AF.tensors(d, cols, tr); cnt = torch.tensor(d.loc[tr, 'bug'].to_numpy(), dtype=torch.float32)
    off = torch.tensor(np.log(d.loc[tr, 'loc_raw'].clip(lower=1).to_numpy()), dtype=torch.float32)
    evs = [(AF.tensors(d, cols, r, st)[:2], d.loc[r, 'loc_raw'].clip(lower=1).to_numpy()) for r in ev_list]
    net = AF.Net({k: v.shape[1] for k, v in Xt.items()}, cfg['fusion'], hp['drop'])
    opt = torch.optim.AdamW(net.parameters(), lr=hp['lr'], weight_decay=hp['wd'])
    yt = (cnt > 0).long(); out = {}; todo = {epochs} if epochs else set(range(AF.EVERY, AF.MAX_EP + 1, AF.EVERY))
    for ep in range(1, max(todo) + 1):
        net.train(); opt.zero_grad()
        eta, zf, z, a = net(Xt, Mt)
        loss = F.poisson_nll_loss(eta + off, cnt, log_input=True)
        if cfg.get('l1'):
            loss = loss + cfg['l1'] * AF.supcon(zf, yt, cfg['tau'])
        if cfg.get('l2'):
            loss = loss + cfg['l2'] * AF.align(z, a, Mt, cfg['align'] == 'pondere')
        loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 5.0); opt.step()
        if ep in todo:
            net.eval()
            with torch.no_grad():
                out[ep] = [np.exp(np.clip(net(X, M)[0].numpy(), -20, 20)) * L for (X, M), L in evs]   # λ · LOC
    return out, net, st


def tune_fusion(d, cols, tr, va, yv, head=None, tune_seeds=(1, 2), fixed=None):
    """Réglage complet (6 × 8 puis 3 × 8 configurations) ou allégé : `fixed` = (cfg, hp ou None). Avec un hp fixé,
    seul le nombre d'époques est choisi ; sans hp, les 8 hp sont réglés pour le cfg fixé (le coût de SupCon croît
    comme le carré du nombre de classes, ce qui rend le réglage complet trop long sur les grands jeux)."""
    def tune(cands):
        best = None
        for c, hp in itertools.product(cands, AF.HP_GRID):
            curves = [train(c, hp, d, cols, tr, [va], s)[0] for s in tune_seeds]
            for ep in curves[0]:
                v = np.mean([ap_(cv[ep][0], yv) for cv in curves])
                if np.isfinite(v) and (best is None or v > best['val_AP']):
                    best = {'cfg': c, 'hp': hp, 'epochs': ep, 'val_AP': round(float(v), 4)}
        return best
    extra = {'head': head} if head else {}
    if fixed:
        cfg, hp = fixed; cfg = {**cfg, **extra}
        best = None
        for h in ([hp] if hp else AF.HP_GRID):
            curves = [train(cfg, h, d, cols, tr, [va], s)[0] for s in tune_seeds]
            for ep in curves[0]:
                v = np.mean([ap_(cv[ep][0], yv) for cv in curves])
                if np.isfinite(v) and (best is None or v > best['val_AP']):
                    best = {'cfg': cfg, 'hp': h, 'epochs': ep, 'val_AP': round(float(v), 4), 'reglage': 'allégé'}
        return best
    base = tune([{'fusion': 'adapt', 'l1': l1, 'tau': t, **extra} for l1 in (0.05, 0.1, 0.3) for t in (0.1, 0.5)])
    return tune([{**base['cfg'], 'l2': l2, 'align': 'pondere'} for l2 in (0.0, 0.05, 0.1)])


def tab_models(d, cols, tr, va, te, fit, yv, seeds):
    X = lambda r: d.loc[r, cols['S'] + cols['E'] + cols['G']].to_numpy(float); P, meta = {}, {}
    for m in ['LR', 'ET', 'RF']:
        mk, grid = CLF[m]
        p_ = max(grid, key=lambda p: ap_(mk(p, 1).fit(X(tr), d.loc[tr, 'y']).predict_proba(X(va))[:, 1], yv))
        P[m] = np.mean([mk(p_, s).fit(X(fit), d.loc[fit, 'y']).predict_proba(X(te))[:, 1] for s in range(100, 100 + (seeds if m != 'LR' else 1))], 0)
        meta[m] = {'param': p_}
    return P, meta


# -------------------------------------------------------------------------------------- S5, S6 : références d'effort
def autospearman(X, names, rho=0.7, vif=5.0):
    """AutoSpearman (Jiarpakdee et al.) sur l'entraînement : corrélations de Spearman > rho, puis VIF > vif."""
    keep = [i for i in range(X.shape[1]) if np.std(X[:, i]) > 0]
    while True:
        R = np.abs(spearmanr(X[:, keep]).correlation) if len(keep) > 2 else np.abs(np.corrcoef(X[:, keep], rowvar=False))
        np.fill_diagonal(R, 0)
        i, j = np.unravel_index(np.argmax(R), R.shape)
        if R[i, j] <= rho:
            break
        mi, mj = R[i].mean(), R[j].mean()          # on retire celle qui est la plus corrélée aux autres
        keep.pop(i if mi >= mj else j)
    while len(keep) > 2:
        Z = (X[:, keep] - X[:, keep].mean(0)) / X[:, keep].std(0)
        v = np.diag(np.linalg.pinv(np.corrcoef(Z, rowvar=False)))
        k = int(np.argmax(v))
        if v[k] <= vif:
            break
        keep.pop(k)
    return [names[i] for i in keep]


def effort_refs(d, tr_fit, te):
    """ManualUp, CBS+, EALR et LR AutoSpearman (log1p puis standardisation), sur les 20 métriques statiques."""
    Xr = lambda r: np.log1p(d.loc[r, FEAT].clip(lower=0).to_numpy(float))
    loc = d.loc[te, 'loc_raw'].clip(lower=1).to_numpy()
    sel = autospearman(Xr(tr_fit), FEAT); idx = [FEAT.index(f) for f in sel]
    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000, class_weight='balanced')).fit(Xr(tr_fit)[:, idx], d.loc[tr_fit, 'y'])
    p = lr.predict_proba(Xr(te)[:, idx])[:, 1]
    dens = d.loc[tr_fit, 'bug'].to_numpy() / d.loc[tr_fit, 'loc_raw'].clip(lower=1).to_numpy()
    ealr = LinearRegression().fit(Xr(tr_fit), dens).predict(Xr(te))
    big = 10.0 * loc.max()
    # Les scores ci-dessous sont lus par S.metric_fn(..._density) comme score / LOC : on passe donc score_voulu × LOC.
    return {'ManualUp': (1.0 / loc) * loc / loc,                       # densité 1/LOC -> plus petites d'abord
            'CBS+': (np.where(p >= 0.5, big, 0) + p / loc) * loc,       # prédites défectueuses d'abord, puis p / LOC
            'EALR': (ealr - ealr.min() + 1e-9) * loc,                   # densité prédite
            'LR-AutoSpearman': p}, sel


def budget(scores, y, loc, b):
    """Rappel en inspectant par score / LOC jusqu'à b % des LOC (règle du préfixe) et LOC réellement consommées."""
    loc = np.maximum(np.asarray(loc, float), 1); o = np.argsort(-np.asarray(scores) / loc, kind='stable')
    c = np.cumsum(loc[o]) / loc.sum(); k = np.searchsorted(c, b, side='right')
    return float(y[o[:k]].sum() / max(y.sum(), 1)), float(c[k - 1]) if k else 0.0, int(k)


# ------------------------------------------------------------------------------------------------------------ exécution
def fixed_for(project, cfg, res):
    """Réglage allégé : projets réservés -> variante de fusion de l'étape 5 pour ce projet (hp re-réglés) ;
    variantes S4 / Poisson -> réglage complet de la configuration de base (cfg et hp), époques re-choisies."""
    if project not in DEV:
        f = json.loads((ROOT / 'results' / 'confirmation' / 'summary.json').read_text())['fusion'][project]['cfg']
        return ({k: v for k, v in f.items()}, None)
    base = cfg.replace('+S4', '').replace('+Poisson', '')
    if base != cfg and base in res['configs']:
        b = res['configs'][base]['fusion']; return ({k: v for k, v in b['cfg'].items() if k != 'head'}, b['hp'])
    return None


def run(project, configs, seeds=10, poisson=False, light=False):
    t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True); torch.set_num_threads(1)
    base = table(project); f = OUT / f'{project}.json'
    res = json.loads(f.read_text()) if f.exists() else {'project': project, 'configs': {}}
    zf = OUT / f'{project}.npz'; Z = dict(np.load(zf, allow_pickle=True)) if zf.exists() else {}
    for cfg in configs:
        extra = cfg.endswith('+S4'); cname = cfg.replace('+S4', '').replace('+Poisson', '')
        d0 = base
        if extra:
            others = [p for p in DEV if p != project]
            d0 = pd.concat([base] + [table(p) for p in others], ignore_index=True)
            for p in [project] + others:
                d0[f'proj_{p}'] = (d0.project == p).astype(float)
            d0['row_id'] = range(len(d0))
        d, cols = represent(d0, cname)
        tr, va, te, fit = splits(project, d, extra)
        yv, yte = d.loc[va, 'y'].to_numpy(), d.loc[te, 'y'].to_numpy()
        t = tune_fusion(d, cols, tr, va, yv, head='poisson' if cfg.endswith('+Poisson') else None,
                        fixed=fixed_for(project, cfg, res) if light else None)
        P = {'Fusion': np.mean([train(t['cfg'], t['hp'], d, cols, fit, [te], s, t['epochs'])[0][t['epochs']][0]
                                for s in range(100, 100 + seeds)], 0)}
        T, tm = tab_models(d, cols, tr, va, te, fit, yv, seeds) if not cfg.endswith('+Poisson') else ({}, {})
        P.update(T)
        for k, v in P.items():
            Z[f'{cfg}__{k}'] = v
        res['configs'][cfg] = {'fusion': t, 'tab': tm, 'cols': {k: len(v) for k, v in cols.items()},
                               'n_train': int(fit.sum()), 'n_train_own': int((fit & (d.project == project)).sum())}
        print(project, cfg, {k: round(ap_(v, yte), 3) for k, v in P.items()}, f'{round(time.time() - t0)}s', flush=True)
        np.savez_compressed(OUT / f'{project}_partiel.npz', **Z); f.write_text(json.dumps(res, indent=1, default=float))
    dte = table(project); te0 = dte.version == VERS_OF[project][-1]; fit0 = dte.version.isin(VERS_OF[project][:-1])
    refs, sel = effort_refs(dte, fit0, te0)
    for k, v in refs.items():
        Z[f'ref__{k}'] = v
    new = dte.loc[te0, 'new_1'].to_numpy() == 1
    res['test'] = {'version': VERS_OF[project][-1], 'n': int(te0.sum()), 'defective': int(dte.loc[te0, 'y'].sum()),
                   'new': int(new.sum()), 'defective_new': int(dte.loc[te0, 'y'].to_numpy()[new].sum())}
    # diagnostic des classes nouvelles (P2) : historique Git présent ? vue évolutive masquée ?
    nn_ = dte.loc[te0 & (dte.new_1 == 1)]
    res['nouvelles'] = {'n': int(len(nn_)), 'avec_historique_git': round(float(nn_['matched'].gt(0).mean()), 3) if len(nn_) else None,
                        'vue_evolutive_masquee': round(float(nn_['matched'].eq(0).mean()), 3) if len(nn_) else None,
                        'commits_depuis_creation_median': float(nn_['commits_since_creation'].median()) if len(nn_) else None,
                        'age_median_jours': float(nn_['first_commit_days'].median()) if len(nn_) else None}
    res['autospearman'] = sel; res['seconds'] = res.get('seconds', 0) + round(time.time() - t0)
    np.savez_compressed(zf, **{**Z, 'y': dte.loc[te0, 'y'].to_numpy(), 'bug': dte.loc[te0, 'bug'].to_numpy(),
                               'loc': dte.loc[te0, 'loc_raw'].to_numpy(), 'new': new, 'names': dte.loc[te0, 'name'].to_numpy()})
    f.write_text(json.dumps(res, indent=1, default=float))


# ------------------------------------------------------------------------------------------------------------ rapport
def metrics_of(s, y, loc, new, real):
    r = {'AP': ap_(s, y), 'Popt': S.metric_fn('Popt_density')(s, y, loc)}
    for b in (10, 20, 30):
        r[f'R@{b}'], r[f'LOC@{b}'], _ = budget(s, y, loc, b / 100)
    for lab, m in (('nouv', new), ('anc', ~new), ('vraies', real)):
        r[f'AP_{lab}'] = ap_(s[m], y[m]) if y[m].sum() and (~y[m].astype(bool)).sum() else None
        r[f'R@20_{lab}'] = budget(s[m], y[m], loc[m], .2)[0] if y[m].sum() else None
    return r


def report(projects=None, n_boot=2000):
    fr = lambda x, sg=False: '—' if x is None or (isinstance(x, float) and np.isnan(x)) else (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    pct = lambda x: '—' if x is None else f'{100 * x:.1f} %'.replace('.', ',')
    md = ['# Retour de l\'encadrante : améliorations par l\'information', '',
          'Généré par `python retour_encadrante.py --report`. Choix faits sur la validation ; test une fois. Projets de '
          'développement : Ant, Camel. Projets réservés : analyse complémentaire (leurs résultats ont déjà été vus à l\'étape 5).', '']
    allres = {}
    for p in (projects or VERS_OF):
        f = OUT / f'{p}.json'
        if not f.exists():
            continue
        res = json.loads(f.read_text()); z = dict(np.load(OUT / f'{p}.npz', allow_pickle=True))
        y, loc, new = z['y'].astype(int), z['loc'].astype(float), z['new'].astype(bool)
        dt = table(p); dt = dt[dt.version == VERS_OF[p][-1]].set_index('name').loc[z['names']]
        real = new & (dt['first_commit_days'] <= dt['window_days']).to_numpy() & (dt['matched'] > 0).to_numpy()
        res['test']['vraiment_nouvelles'] = int(real.sum()); res['test']['defective_vraiment_nouvelles'] = int(y[real].sum())
        scores = {k: v for k, v in z.items() if '__' in k}
        rows = {k: metrics_of(v, y, loc, new, real) for k, v in scores.items()}
        pairs = {}
        cfgs = [c for c in res['configs']]
        for c in cfgs:
            for m in ('Fusion', 'ET', 'LR', 'RF'):
                k = f'{c}__{m}'
                if k not in scores:
                    continue
                if c != 'R0' and f'R0__{m}' in scores:
                    pairs[f'{k} vs R0'] = [round(x, 4) for x in S.paired_bootstrap(scores[k], scores[f'R0__{m}'], y, loc, 'AP', n=n_boot)]
            if f'{c}__Fusion' in scores and f'{c}__ET' in scores:
                pairs[f'{c}__Fusion vs ET'] = [round(x, 4) for x in S.paired_bootstrap(scores[f'{c}__Fusion'], scores[f'{c}__ET'], y, loc, 'AP', n=n_boot)]
        allres[p] = {'test': res['test'], 'nouvelles': res['nouvelles'], 'metrics': rows, 'pairs': pairs, 'configs': res['configs'],
                     'autospearman': res.get('autospearman')}
        t = res['test']; nv = res['nouvelles']
        md += [f'## {p} (test {t["version"]} : {t["n"]} classes, {t["defective"]} défectueuses ; {t["new"]} nouvelles, '
               f'dont {t["defective_new"]} défectueuses ; {t["vraiment_nouvelles"]} réellement créées depuis la version précédente, '
               f'dont {t["defective_vraiment_nouvelles"]} défectueuses)', '',
               f'Classes nouvelles du test : {pct(nv["avec_historique_git"])} ont un historique Git (vue évolutive non masquée), '
               f'âge médian {fr(nv["age_median_jours"])} jours, {fr(nv["commits_depuis_creation_median"])} commits médians depuis la création.', '',
               '| Config. | Modèle | AP val. (fusion) | AP | Δ AP vs R0 (p) | AP nouv. / anc. / vraies nouv. | R@10 | R@20 (LOC lues) | R@30 | R@20 nouv. / anc. | Popt |',
               '|---|---|---|---|---|---|---|---|---|---|---|']
        for k, r in rows.items():
            c, m = k.split('__'); pr = pairs.get(f'{k} vs R0')
            va = fr(res['configs'][c]['fusion']['val_AP']) if c in res['configs'] and m == 'Fusion' else ''
            md.append(f"| {c} | {m} | {va} | {fr(r['AP'])} | {fr(pr[0], True) + ' (' + fr(pr[3]) + ')' if pr else '—'} | "
                      f"{fr(r['AP_nouv'])} / {fr(r['AP_anc'])} / {fr(r['AP_vraies'])} | {fr(r['R@10'])} | {fr(r['R@20'])} ({pct(r['LOC@20'])}) | {fr(r['R@30'])} | "
                      f"{fr(r['R@20_nouv'])} / {fr(r['R@20_anc'])} | {fr(r['Popt'])} |")
        fe = [f'| {k} | {fr(v[0], True)} [{fr(v[1], True)} ; {fr(v[2], True)}] ({fr(v[3])}) |' for k, v in pairs.items() if k.endswith('vs ET')]
        if fe:
            md += ['', '| Fusion contre ExtraTrees (mêmes entrées) | Δ AP [IC 95 %] (p) |', '|---|---|'] + fe
        md += ['', f"LR AutoSpearman : variables gardées sur l'entraînement = {', '.join(res.get('autospearman') or [])}.", '']
    (OUT / 'summary.json').write_text(json.dumps(allres, indent=1, default=float))
    (ROOT / 'RETOUR_ENCADRANTE.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


# ------------------------------------------------------------------------------------------ bonus : TabPFN sur Colab
def export_tabpfn(cfg):
    """Écrit results/retour/tabpfn_inputs/<projet>.csv : mêmes entrées (vues S+E+G de `cfg`) et mêmes partitions."""
    out = OUT / 'tabpfn_inputs'; out.mkdir(parents=True, exist_ok=True)
    for p in VERS_OF:
        d, cols = represent(table(p), cfg); tr, va, te, fit = splits(p, d, False)
        x = d[cols['S'] + cols['E'] + cols['G']].copy()
        x['split'] = np.select([te, va, tr], ['test', 'val', 'train'], 'none')
        x[['y', 'bug', 'loc_raw', 'new_1', 'name', 'version']] = d[['y', 'bug', 'loc_raw', 'new_1', 'name', 'version']]
        x[x.split != 'none'].to_csv(out / f'{p}.csv', index=False)
    (out / 'config.txt').write_text(cfg + '\n'); print('->', out)


def import_tabpfn(path):
    """Ajoute les scores TabPFN calculés sur Colab (colonnes project, name, score) aux résultats de chaque projet."""
    s = pd.read_csv(path); cfg = (OUT / 'tabpfn_inputs' / 'config.txt').read_text().strip()
    for p, g in s.groupby('project'):
        zf = OUT / f'{p}.npz'
        if not zf.exists():
            continue
        Z = dict(np.load(zf, allow_pickle=True)); sc = dict(zip(g.name, g.score))
        Z[f'{cfg}__TabPFN'] = np.array([sc[n] for n in Z['names']]); np.savez_compressed(zf, **Z)
        print(p, 'TabPFN AP =', round(ap_(Z[f'{cfg}__TabPFN'], Z['y']), 3))


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--project'); a.add_argument('--configs', nargs='+', default=CONFIGS)
    a.add_argument('--seeds', type=int, default=10); a.add_argument('--report', action='store_true'); a.add_argument('--projects', nargs='+')
    a.add_argument('--export-tabpfn'); a.add_argument('--import-tabpfn'); a.add_argument('--light', action='store_true'); a = a.parse_args()
    if a.export_tabpfn:
        export_tabpfn(a.export_tabpfn)
    elif a.import_tabpfn:
        import_tabpfn(a.import_tabpfn)
    else:
        report(a.projects) if a.report else run(a.project, a.configs, a.seeds, light=a.light)

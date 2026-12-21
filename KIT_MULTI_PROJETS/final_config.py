"""Point 1 du retour du 20/12/2026 : configuration finale figée sur la validation, puis UN SEUL passage sur les six
projets réservés.

Règles fixées AVANT tout calcul (commit daté avant la première exécution de `freeze`) :
  * Données de réglage : Ant et Camel, plis de validation d'etape6.py (Ant 1.3–1.4→1.5, 1.3–1.5→1.6 ; Camel 1.0→1.2,
    1.0–1.2→1.4). Les versions de test d'Ant et de Camel ne sont jamais lues (etape6.load).
  * Entrées : R0 (vues S + E + G), avec ou sans le label de la version précédente (prev_bug).
  * Modèles : LR3 (régression logistique sur les trois vues) et ET3 (ExtraTrees, 500 arbres, 5 graines). Un seul réglage
    pour tous les projets : C de LR3 et min_samples_leaf d'ET3 choisis sur l'AP moyenne des 4 plis (Ant et Camel ensemble).
  * Ensemble : moyenne des rangs (rang dans la version ramené à ]0, 1]) de LR3 et ET3 ; pour les classes sans historique
    Git (matched = 0), rang de LR3 seul. Variante « + Rhazi » : moyenne des rangs de LR3, ET3 et Rhazi (20 métriques,
    D = 64) ; classes sans historique Git : moyenne des rangs de LR3 et Rhazi. N et le nombre d'époques de Rhazi :
    un seul réglage, choisi sur l'AP moyenne des 4 plis (graines 1 et 2, scores moyennés).
  * Choix, dans cet ordre, toujours sur la moyenne des deux projets (moyenne des plis de chaque projet) :
      1. prev_bug oui / non : AP de l'ensemble ; ajouté seulement si l'AP est strictement plus haute ;
      2. Rhazi oui / non : AP ; ajouté seulement si l'AP est strictement plus haute ;
      3. γ unique dans {0 ; 0,25 ; … ; 1,5} sur le Popt (ordre d'inspection score / LOC^γ).
  * La configuration est écrite dans results/final/config_final.json, commitée et datée. `check` rejoue le script
    final de bout en bout sur les plis de validation d'Ant et de Camel et doit retrouver les mêmes valeurs.
  * `heldout` (passage unique) : Xalan, Xerces, POI, Synapse, Velocity, Log4j ; entraînement sur toutes les versions
    avant la version de test, prédiction de la version de test. Refuse de tourner sans FINAL_GO=1 et si
    results/final/heldout.json existe déjà. Tableaux (markdown, LaTeX) et figure générés par le script.

Usage :
  python final_config.py freeze      -> results/final/config_final.json, freeze.json
  python final_config.py check       -> results/final/check.json
  FINAL_GO=1 python final_config.py heldout   -> results/final/heldout.json, FINAL_HELDOUT.md, tab_final.tex, fig_final.png
"""
import argparse, datetime, json, os, subprocess, sys, time, warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
warnings.filterwarnings('ignore')
import etape6 as E6  # noqa: E402
import retour_encadrante as RE  # noqa: E402

OUT = ROOT / 'results' / 'final'
DEV = ['ant', 'camel']
HELD = ['xalan', 'xerces', 'poi', 'synapse', 'velocity', 'log4j']
LR, ET = RE.CLF['LR'], RE.CLF['ET']   # (constructeur, grille)
ET_SEEDS = range(100, 105)
RHAZI_SEEDS = (1, 2)


# ------------------------------------------------------------------------------------------------------ briques
def prank(s):
    s = np.asarray(s, float); return rankdata(s) / len(s)


def ensemble(pl, pe, matched, pr=None):
    rl, re_ = prank(pl), prank(pe); m = np.asarray(matched) > 0
    if pr is None:
        return np.where(m, (rl + re_) / 2, rl)
    rr = prank(pr)
    return np.where(m, (rl + re_ + rr) / 3, (rl + rr) / 2)


def X3(d, cols):
    return d[cols['S'] + cols['E'] + cols['G']].to_numpy(float)


def fit_lr(C, X, y, Xq):
    return LR[0](C, 1).fit(X, y).predict_proba(Xq)[:, 1]


def fit_et(msl, X, y, Xq):
    return np.mean([ET[0](msl, s).fit(X, y).predict_proba(Xq)[:, 1] for s in ET_SEEDS], 0)


def fit_rhazi(N, ep, X, y, Xq):
    sc = [E6.rhazi_scores(X, y, [Xq], [N], [ep], s, 64)[(N, ep)][0] for s in RHAZI_SEEDS]
    return np.mean(sc, 0)


def git_commit():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT).decode().strip()
    except Exception:
        return None


def mean2(per_proj):
    """Moyenne des deux projets d'une métrique {projet: {pli: {AP,...}}}."""
    return {k: float(np.mean([np.mean([f[k] for f in per_proj[p].values()]) for p in per_proj])) for k in ('AP', 'R@20', 'Popt')}


# ------------------------------------------------------------------------------------------------------ figer
def dev_data(add):
    out = {}
    for p in DEV:
        d0 = E6.load(p); d, cols = E6.represent(d0, add); out[p] = (d, cols, E6.fold_masks(p, d))
    return out


def freeze():
    OUT.mkdir(parents=True, exist_ok=True); t0 = time.time(); log = {'variants': {}}
    preds = {}
    for vn, add in (('base', ()), ('+prev_bug', ('prev_bug',))):
        D = dev_data(add)
        # 1. réglage commun de LR3 et ET3 (AP moyenne des 4 plis)
        ap = {('LR', C): [] for C in LR[1]} | {('ET', m): [] for m in ET[1]}
        for p, (d, cols, masks) in D.items():
            X, y = X3(d, cols), d.y.to_numpy()
            for tr, va, v in masks:
                for C in LR[1]:
                    ap[('LR', C)].append(RE.ap_(fit_lr(C, X[tr], y[tr], X[va]), y[va]))
                for m in ET[1]:
                    ap[('ET', m)].append(RE.ap_(ET[0](m, 1).fit(X[tr], y[tr]).predict_proba(X[va])[:, 1], y[va]))
        C = max(LR[1], key=lambda c: np.mean(ap[('LR', c)])); msl = max(ET[1], key=lambda m: np.mean(ap[('ET', m)]))
        res = {'LR_C': C, 'ET_msl': msl, 'grid_AP': {f'{k[0]}={k[1]}': round(float(np.mean(v)), 4) for k, v in ap.items()}}
        per = {'LR3': {}, 'ET3': {}, 'Ens': {}}
        for p, (d, cols, masks) in D.items():
            X, y = X3(d, cols), d.y.to_numpy()
            for k in per:
                per[k][p] = {}
            for tr, va, v in masks:
                pl, pe = fit_lr(C, X[tr], y[tr], X[va]), fit_et(msl, X[tr], y[tr], X[va])
                preds[(vn, p, v)] = (pl, pe, d.matched.to_numpy()[va], y[va], d.loc_raw.to_numpy()[va])
                for k, s in (('LR3', pl), ('ET3', pe), ('Ens', ensemble(pl, pe, d.matched.to_numpy()[va]))):
                    per[k][p][v] = E6.metr(s, y[va], d.loc_raw.to_numpy()[va])
        res['val'] = {k: mean2(per[k]) for k in per}; res['val_per_fold'] = per
        log['variants'][vn] = res; print(vn, res['LR_C'], res['ET_msl'], res['val'], round(time.time() - t0), 's', flush=True)
    vb = 'base' if log['variants']['+prev_bug']['val']['Ens']['AP'] <= log['variants']['base']['val']['Ens']['AP'] else '+prev_bug'
    # 2. Rhazi : réglage commun (N, époques) à partir des caches de la tâche B, puis variante + Rhazi
    grid = {}
    for p in DEV:
        for _, _, v in E6.fold_masks(p, E6.load(p)):
            z = [np.load(E6.OUT / 'cache' / f'B_{p}_Rhazi20_{v}_{s}.npz') for s in RHAZI_SEEDS]
            for k in z[0].files:
                grid.setdefault(tuple(int(x) for x in k.split('_')), {})[(p, v)] = np.mean([zz[k] for zz in z], 0)
    ap_r = {k: np.mean([RE.ap_(g[(p, v)], preds[(vb, p, v)][3]) for (p, v) in g]) for k, g in grid.items()}
    N, ep = max(ap_r, key=ap_r.get)
    per_r = {'Rhazi': {}, 'Ens+Rhazi': {}}
    for (p, v), pr in grid[(N, ep)].items():
        pl, pe, mt, y, loc = preds[(vb, p, v)]
        per_r['Rhazi'].setdefault(p, {})[v] = E6.metr(pr, y, loc)
        per_r['Ens+Rhazi'].setdefault(p, {})[v] = E6.metr(ensemble(pl, pe, mt, pr), y, loc)
    log['rhazi'] = {'N': N, 'epochs': ep, 'val_AP_grid_best': round(float(ap_r[(N, ep)]), 4),
                    'val': {k: mean2(v) for k, v in per_r.items()}, 'val_per_fold': per_r}
    use_r = log['rhazi']['val']['Ens+Rhazi']['AP'] > log['variants'][vb]['val']['Ens']['AP']
    # 3. γ unique sur le Popt de l'ensemble retenu
    def ens_of(p, v):
        pl, pe, mt, y, loc = preds[(vb, p, v)]
        return ensemble(pl, pe, mt, grid[(N, ep)][(p, v)] if use_r else None), y, loc
    keys = [(p, v) for (vv, p, v) in preds if vv == vb]
    gam = {g: float(np.mean([np.mean([E6.metr(*ens_of(p, v), g)['Popt'] for (pp, v) in keys if pp == p]) for p in DEV]))
           for g in E6.GAMMAS}
    gamma = max(E6.GAMMAS, key=lambda g: gam[g])
    final_val = {p: {v: E6.metr(*ens_of(p, v), gamma) for (pp, v) in keys if pp == p} for p in DEV}
    log['gamma_Popt'] = gam
    cfg = {'date': datetime.datetime.now().isoformat(timespec='seconds'), 'code_commit': git_commit(),
           'inputs': 'R0' + (' + prev_bug' if vb == '+prev_bug' else ''), 'prev_bug': vb == '+prev_bug',
           'LR3_C': log['variants'][vb]['LR_C'], 'ET3_min_samples_leaf': log['variants'][vb]['ET_msl'], 'ET3_seeds': list(ET_SEEDS),
           'rhazi': {'used': bool(use_r), 'N': N, 'epochs': ep, 'D': 64, 'seeds': list(RHAZI_SEEDS)},
           'gamma': gamma, 'ensemble': 'rang moyen LR3 + ET3' + (' + Rhazi' if use_r else '') + ' ; sans historique Git : LR3' + (' + Rhazi' if use_r else '') + ' seul(s)',
           'validation': {'mean_two_projects': mean2(final_val), 'per_fold': final_val}}
    json.dump(log, open(OUT / 'freeze.json', 'w'), indent=1, default=float)
    json.dump(cfg, open(OUT / 'config_final.json', 'w'), indent=1, default=float)
    print(json.dumps(cfg, indent=1, default=float)); print(round(time.time() - t0), 's')


# ------------------------------------------------------------------------------------------------------ script final
def predict(cfg, d, cols, tr, te):
    """Score final pour les lignes te, entraînement sur tr, configuration cfg. Renvoie aussi les composantes."""
    X, y = X3(d, cols), d.y.to_numpy()
    pl = fit_lr(cfg['LR3_C'], X[tr], y[tr], X[te]); pe = fit_et(cfg['ET3_min_samples_leaf'], X[tr], y[tr], X[te])
    pr = None
    if cfg['rhazi']['used']:
        XR = d[RE.FEAT].to_numpy(float); pr = fit_rhazi(cfg['rhazi']['N'], cfg['rhazi']['epochs'], XR[tr], y[tr], XR[te])
    return ensemble(pl, pe, d.matched.to_numpy()[te], pr), {'LR3': pl, 'ET3': pe, 'Rhazi': pr}


def add_prev(d, V):
    lab = dict(zip(zip(d.name, d.version), d.y)); prev = {v: (V[V.index(v) - 1] if V.index(v) else None) for v in V}
    d['prev_bug'] = [lab.get((n, prev[v]), 0) for n, v in zip(d.name, d.version)]
    return d


def check():
    cfg = json.load(open(OUT / 'config_final.json')); add = ('prev_bug',) if cfg['prev_bug'] else (); res = {}
    for p, (d, cols, masks) in dev_data(add).items():
        res[p] = {}
        for tr, va, v in masks:
            s, _ = predict(cfg, d, cols, tr, va)
            res[p][v] = E6.metr(s, d.y.to_numpy()[va], d.loc_raw.to_numpy()[va], cfg['gamma'])
    ref = cfg['validation']['per_fold']
    diff = max(abs(res[p][v][k] - ref[p][v][k]) for p in res for v in res[p] for k in ('AP', 'R@20', 'Popt'))
    out = {'per_fold': res, 'max_abs_diff_vs_freeze': diff, 'ok': diff < 1e-6}
    json.dump(out, open(OUT / 'check.json', 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))


def heldout():
    assert os.environ.get('FINAL_GO') == '1', 'passage unique : FINAL_GO=1 requis'
    assert not (OUT / 'heldout.json').exists(), 'le passage unique a déjà eu lieu (results/final/heldout.json)'
    cfg = json.load(open(OUT / 'config_final.json')); add = ('prev_bug',) if cfg['prev_bug'] else ()
    res = {'config': cfg, 'date': datetime.datetime.now().isoformat(timespec='seconds'), 'code_commit': git_commit(), 'projects': {}}
    for p in HELD:
        V = RE.VERS_OF[p]; d0 = add_prev(RE.table(p), V); d, cols = E6.represent(d0, add)
        tr, te = d.version.isin(V[:-1]).to_numpy(), (d.version == V[-1]).to_numpy()
        y, loc = d.y.to_numpy()[te], d.loc_raw.to_numpy()[te]
        s, comp = predict(cfg, d, cols, tr, te)
        X20 = d[RE.FEAT].to_numpy(float)
        lr20 = fit_lr(0.01, X20[tr], d.y.to_numpy()[tr], X20[te])   # référence : LR sur les 20 métriques, C = 0,01 (réglage d'etape6)
        r = {'test': V[-1], 'train': V[:-1], 'n': int(te.sum()), 'bug_rate': float(y.mean()),
             'Final': E6.metr(s, y, loc, cfg['gamma']), 'LR3': E6.metr(comp['LR3'], y, loc, cfg['gamma']),
             'ET3': E6.metr(comp['ET3'], y, loc, cfg['gamma']), 'LR20': E6.metr(lr20, y, loc, cfg['gamma'])}
        if comp['Rhazi'] is not None:
            r['Rhazi'] = E6.metr(comp['Rhazi'], y, loc, cfg['gamma'])
        res['projects'][p] = r; print(p, {k: v for k, v in r.items() if isinstance(v, dict)}, flush=True)
        json.dump(res, open(OUT / 'heldout.json.partial', 'w'), indent=1, default=float)
    json.dump(res, open(OUT / 'heldout.json', 'w'), indent=1, default=float); (OUT / 'heldout.json.partial').unlink()
    tables(res)


def tables(res):
    models = [m for m in ('Final', 'LR3', 'ET3', 'Rhazi', 'LR20') if all(m in r for r in res['projects'].values())]
    f = lambda x: f'{x:.3f}'.replace('.', ',')
    L = ['# Passage unique sur les six projets réservés', '', f"Configuration : `results/final/config_final.json` (figée le {res['config']['date']}). Passage le {res['date']}.", '']
    for k in ('AP', 'R@20', 'Popt'):
        L += [f'## {k}', '', '| Projet (test) | ' + ' | '.join(models) + ' |', '|---' * (len(models) + 1) + '|']
        for p, r in res['projects'].items():
            L.append(f"| {p} {r['test']} | " + ' | '.join(f(r[m][k]) for m in models) + ' |')
        L.append('| Moyenne | ' + ' | '.join(f(np.mean([r[m][k] for r in res['projects'].values()])) for m in models) + ' |'); L.append('')
    (ROOT / 'FINAL_HELDOUT.md').write_text('\n'.join(L))
    T = ['\\begin{table}[t]\\centering\\caption{Passage unique sur les six projets réservés (AP ; configuration figée sur la validation d’Ant et de Camel).}\\label{tab:final}',
         '\\resizebox{\\columnwidth}{!}{\\begin{tabular}{l' + 'c' * len(models) + '}\\toprule', 'Projet & ' + ' & '.join(models) + ' \\\\\\midrule']
    for p, r in res['projects'].items():
        T.append(f"{p.capitalize()} {r['test']} & " + ' & '.join(f(r[m]['AP']) for m in models) + ' \\\\')
    T += ['\\midrule Moyenne & ' + ' & '.join(f(np.mean([r[m]['AP'] for r in res['projects'].values()])) for m in models) + ' \\\\', '\\bottomrule\\end{tabular}}\\end{table}']
    (OUT / 'tab_final.tex').write_text('\n'.join(T) + '\n')
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    P = list(res['projects']); w = .8 / len(models); fig, ax = plt.subplots(figsize=(7, 3.6))
    for i, m in enumerate(models):
        ax.bar(np.arange(len(P)) + i * w, [res['projects'][p][m]['AP'] for p in P], w, label=m)
    ax.set_xticks(np.arange(len(P)) + w * (len(models) - 1) / 2); ax.set_xticklabels([f"{p.capitalize()} {res['projects'][p]['test']}" for p in P], fontsize=8)
    ax.set_ylabel('AP'); ax.legend(fontsize=7, ncol=len(models)); fig.tight_layout(); fig.savefig(OUT / 'fig_final.png', dpi=200)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd', choices=['freeze', 'check', 'heldout', 'tables'])
    a = ap.parse_args()
    if a.cmd == 'tables':
        tables(json.load(open(OUT / 'heldout.json')))
    else:
        {'freeze': freeze, 'check': check, 'heldout': heldout}[a.cmd]()

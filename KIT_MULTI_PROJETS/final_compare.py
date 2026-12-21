"""Retour du 21/12, point 1 : compléter le run final avec Rhazi (20 métriques et enrichi), ManualUp et EALR sur les six
projets réservés, avec la configuration figée du 21/12 et les mêmes règles.

Règles fixées AVANT toute exécution (ce fichier est commité avant de tourner) :
  * Projets et versions : ceux du passage unique (results/final/heldout.json) ; entraînement sur toutes les versions
    avant la version de test, prédiction de la version de test.
  * Modèle final : results/final/config_final.json, inchangé. Ses scores par classe sont recalculés (mêmes graines,
    calcul déterministe) et le script VÉRIFIE qu'ils redonnent exactement les métriques de heldout.json (sinon arrêt).
  * Rhazi 20 métriques : D = 64, N et époques figés le 21/12 sur la validation (config_final.json : N = rhazi.N,
    epochs = rhazi.epochs), graines 1 et 2, scores moyennés.
  * Rhazi enrichi : entrées S + E (sans variations entre versions) + G de R0, D = 16, comme la tâche B. N et époques :
    un seul réglage commun, choisi sur l'AP moyenne des 4 plis de validation d'Ant et de Camel à partir des caches de la
    tâche B (graines 1 et 2), avant d'ouvrir les projets réservés.
  * ManualUp (classes les plus petites d'abord) et EALR (régression linéaire de bugs / LOC sur log1p des 20 métriques,
    tri par densité prédite) : fonctions existantes retour_encadrante.effort_refs, inchangées.
  * Ordre d'inspection pour R@20 et Popt : score / LOC^γ avec le γ figé (= 1) pour tous les modèles.
  * Comparaisons : Final contre Rhazi20, RhaziEnr, ManualUp, EALR (et, pour mémoire, LR20, LR3, ET3). Pour chaque
    métrique (AP, R@20, Popt) : écart moyen Final − référence sur les projets, IC 95 % par bootstrap stratifié par projet
    (2 000 tirages ; dans chaque tirage, les classes de chaque projet sont rééchantillonnées avec remise à l'intérieur
    du projet, puis on fait la moyenne des écarts des projets ; graine 0), et nombre de projets où l'écart est > 0.
  * Sous-ensembles : six projets ; sans POI ; sans Xalan ni Log4j.

Usage : python final_compare.py   -> results/final/compare.json, scores_heldout.npz, FINAL_COMPARE.md
"""
import json, sys, time, warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
warnings.filterwarnings('ignore')
import etape6 as E6  # noqa: E402
import retour_encadrante as RE  # noqa: E402
import final_config as FC  # noqa: E402

OUT = FC.OUT
SUBSETS = {'six projets': FC.HELD, 'sans POI': [p for p in FC.HELD if p != 'poi'],
           'sans Xalan ni Log4j': [p for p in FC.HELD if p not in ('xalan', 'log4j')]}
REFS = ['Rhazi20', 'RhaziEnr', 'ManualUp', 'EALR', 'LR20', 'LR3', 'ET3']
MET = ('AP', 'R@20', 'Popt')


def rhazi_enr_param():
    """(N, époques) communs de Rhazi enrichi, choisis sur les 4 plis de validation (caches de la tâche B)."""
    grid = {}
    for p in FC.DEV:
        d0 = E6.load(p); d, _ = E6.represent(d0); y = d.y.to_numpy()
        for _, va, v in E6.fold_masks(p, d):
            z = [np.load(E6.OUT / 'cache' / f'B_{p}_RhaziEnr_{v}_{s}.npz') for s in FC.RHAZI_SEEDS]
            for k in z[0].files:
                grid.setdefault(tuple(int(x) for x in k.split('_')), []).append(RE.ap_(np.mean([zz[k] for zz in z], 0), y[va]))
    ap = {k: float(np.mean(v)) for k, v in grid.items()}
    best = max(ap, key=ap.get)
    return best, ap[best]


def scores(cfg, enr):
    cache = OUT / 'scores_heldout.npz'
    S = dict(np.load(cache, allow_pickle=True)) if cache.exists() else {}
    held = json.load(open(OUT / 'heldout.json'))
    add = ('prev_bug',) if cfg['prev_bug'] else ()
    for p in FC.HELD:
        V = RE.VERS_OF[p]; d0 = FC.add_prev(RE.table(p), V)
        d, cols = E6.represent(d0, add); db, cb = E6.represent(d0)
        tr, te = d.version.isin(V[:-1]).to_numpy(), (d.version == V[-1]).to_numpy(); y = d.y.to_numpy()
        S[f'{p}|y'] = y[te]; S[f'{p}|loc'] = d.loc_raw.to_numpy()[te]
        if f'{p}|Final' not in S:
            s, comp = FC.predict(cfg, d, cols, tr, te)
            S[f'{p}|Final'], S[f'{p}|LR3'], S[f'{p}|ET3'] = s, comp['LR3'], comp['ET3']
            X20 = d[RE.FEAT].to_numpy(float); S[f'{p}|LR20'] = FC.fit_lr(0.01, X20[tr], y[tr], X20[te])
            ref, _ = RE.effort_refs(d0, tr, te)
            S[f'{p}|ManualUp'], S[f'{p}|EALR'] = ref['ManualUp'], ref['EALR']
        for k in ('Final', 'LR3', 'ET3', 'LR20'):     # vérification : mêmes métriques que le passage unique
            m = E6.metr(S[f'{p}|{k}'], y[te], d.loc_raw.to_numpy()[te], cfg['gamma'])
            assert all(abs(m[q] - held['projects'][p][k][q]) < 1e-9 for q in MET), (p, k, m, held['projects'][p][k])
        if f'{p}|Rhazi20' not in S:
            X = d[RE.FEAT].to_numpy(float); t0 = time.time()
            S[f'{p}|Rhazi20'] = FC.fit_rhazi(cfg['rhazi']['N'], cfg['rhazi']['epochs'], X[tr], y[tr], X[te])
            print(p, 'Rhazi20', round(time.time() - t0), 's', flush=True); np.savez_compressed(cache, **S)
        if f'{p}|RhaziEnr' not in S:
            E_nd = [c for c in cb['E'] if not c.startswith(('d1_', 'd2_'))]
            X = db[cb['S'] + E_nd + cb['G']].to_numpy(float); t0 = time.time()
            S[f'{p}|RhaziEnr'] = np.mean([E6.rhazi_scores(X[tr], y[tr], [X[te]], [enr[0]], [enr[1]], s, 16)[enr][0]
                                          for s in FC.RHAZI_SEEDS], 0)
            print(p, 'RhaziEnr', round(time.time() - t0), 's', flush=True); np.savez_compressed(cache, **S)
        np.savez_compressed(cache, **S)
    return S


def per_project(S, gamma, idx=None):
    out = {}
    for p in FC.HELD:
        y, loc = S[f'{p}|y'], S[f'{p}|loc']; i = idx[p] if idx is not None else slice(None)
        out[p] = {m: E6.metr(S[f'{p}|{m}'][i], y[i], loc[i], gamma) for m in ['Final'] + REFS}
    return out


def main():
    cfg = json.load(open(OUT / 'config_final.json'))
    enr, enr_ap = rhazi_enr_param(); print('RhaziEnr (N, époques) =', enr, 'AP val', round(enr_ap, 4), flush=True)
    S = scores(cfg, enr); g = cfg['gamma']
    base = per_project(S, g)
    rng = np.random.default_rng(0); B = 2000; boot = []
    for _ in range(B):
        idx = {p: rng.integers(0, len(S[f'{p}|y']), len(S[f'{p}|y'])) for p in FC.HELD}
        if any(S[f'{p}|y'][idx[p]].sum() in (0, len(idx[p])) for p in FC.HELD):
            continue
        boot.append(per_project(S, g, idx))
    res = {'rhazi20': {'N': cfg['rhazi']['N'], 'epochs': cfg['rhazi']['epochs']},
           'rhaziEnr': {'N': enr[0], 'epochs': enr[1], 'val_AP': enr_ap}, 'n_boot': len(boot),
           'per_project': base, 'comparisons': {}}
    for sub, P in SUBSETS.items():
        res['comparisons'][sub] = {}
        for r in REFS:
            c = {}
            for q in MET:
                diff = [base[p]['Final'][q] - base[p][r][q] for p in P]
                bd = [np.mean([b[p]['Final'][q] - b[p][r][q] for p in P]) for b in boot]
                c[q] = {'mean_final': float(np.mean([base[p]['Final'][q] for p in P])), 'mean_ref': float(np.mean([base[p][r][q] for p in P])),
                        'diff': float(np.mean(diff)), 'ci95': [float(x) for x in np.percentile(bd, [2.5, 97.5])],
                        'n_pos': int(sum(x > 0 for x in diff)), 'n': len(P)}
            res['comparisons'][sub][r] = c
    json.dump(res, open(OUT / 'compare.json', 'w'), indent=1, default=float)
    report(res)


def report(res):
    f = lambda x: f'{x:.3f}'.replace('.', ','); s = lambda x: f'{x:+.3f}'.replace('.', ',')
    L = ['# Run final complet : Final contre Rhazi, ManualUp et EALR (six projets réservés)', '',
         f"Configuration figée du 21/12 (`results/final/config_final.json`). Rhazi 20 métriques : N = {res['rhazi20']['N']}, "
         f"{res['rhazi20']['epochs']} époques ; Rhazi enrichi : N = {res['rhaziEnr']['N']}, {res['rhaziEnr']['epochs']} époques "
         f"(choisis sur la validation). Écart = Final − référence ; IC 95 % par bootstrap stratifié par projet ({res['n_boot']} tirages) ; "
         '« > 0 » = nombre de projets où Final fait mieux.', '']
    for q in MET:
        L += [f'## {q}', '', '| Référence | ' + ' | '.join(f'{sub} : écart [IC 95 %], > 0' for sub in res['comparisons']) + ' |',
              '|---' * (1 + len(res['comparisons'])) + '|']
        for r in REFS:
            cells = []
            for sub, C in res['comparisons'].items():
                c = C[r][q]; cells.append(f"{s(c['diff'])} [{s(c['ci95'][0])} ; {s(c['ci95'][1])}], {c['n_pos']}/{c['n']}")
            L.append(f'| {r} | ' + ' | '.join(cells) + ' |')
        L.append('')
    L += ['## Valeurs par projet (AP / R@20 / Popt)', '', '| Projet | ' + ' | '.join(['Final'] + REFS) + ' |', '|---' * (2 + len(REFS)) + '|']
    for p, r in res['per_project'].items():
        L.append(f'| {p} | ' + ' | '.join(f"{f(r[m]['AP'])} / {f(r[m]['R@20'])} / {f(r[m]['Popt'])}" for m in ['Final'] + REFS) + ' |')
    (ROOT / 'FINAL_COMPARE.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()

"""Étape 4 de la fiche : fusion adaptative à trois vues, contraste supervisé et alignement pondéré.

Population complète (toutes les classes, nouvelles comprises) ; partition chronologique : Ant 1.3–1.5 / 1.6 / 1.7,
Camel 1.0–1.2 / 1.4 / 1.6. Trois vues par classe (fiche §4.2) :
  S  statique      : 20 métriques de la version cible (toujours disponible) ;
  E  évolutive     : variations x_t - x_{t-1}, x_{t-1} - x_{t-2} + variables Git de C4 (étape 3b) ;
                     masque m_E = 1 si la classe existait à la version précédente OU a un historique Git ;
  G  relationnelle : descripteurs du graphe d'imports reconstruit depuis Git (degrés, isolement, moyenne des
                     métriques des classes importées) — l'étape 3c conduit à préférer des descripteurs à un GNN ;
                     masque m_G = 1 si le source de la classe est dans le dépôt au tag (une classe isolée garde m_G = 1).
Chaque vue -> MLP (-> 32 -> 16). Fusions comparées, à budget de réglage égal (fiche §4.3, §4.6) :
  concat   concaténation des trois vecteurs (vues absentes mises à 0) -> classifieur ;
  mean     moyenne fixe des vues disponibles ;
  gate     fusion apprise classique : softmax(MLP([zS, zE, zG])), sans masque ni indicateur ;
  adapt    fusion adaptative : scores a_v = MLP([zS, zE, zG, indicateurs]), softmax MASQUÉ par m_v ;
           indicateurs : nombre de versions disponibles, présence Git, degrés, couverture du graphe.
Pertes : L = BCE + λ1 SupCon(z fusionné, température τ) + λ2 alignement ; alignement « fixe » (poids égaux) ou
« pondéré » q_vu = α_v α_u détachés du gradient (fiche §4.5). λ1, τ, λ2 choisis sur la validation.
Sorties : AP, rappel à 10/20/30 % des LOC (tri p / LOC), Popt ; écarts appariés ; robustesse par sous-groupe
(classes nouvelles, isolées) et par retrait de vue au test.

Usage : python adaptive_fusion.py --project ant   ->  results/adaptive_fusion/<projet>.json + ADAPTIVE_FUSION_<PROJET>.md
"""
import argparse, itertools, json, sys, time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
import git_ablation_full as GA  # noqa: E402
from git_ablation import GIT_BASE  # noqa: E402
from tcn_vs_deltas import CLF  # noqa: E402
import stats as S  # noqa: E402

FEAT = GA.FEAT
HP_GRID = [dict(lr=lr, wd=wd, drop=dr) for lr, wd, dr in itertools.product([1e-3, 3e-3], [1e-4, 1e-3], [0.1, 0.3])]
MAX_EP, EVERY = 300, 10


def build(project):
    GA.PROJECT = project; d = GA.table()
    g = pd.read_csv(ROOT / 'data_csv' / 'graph' / f'{project}.csv', dtype={'version': str})
    srcs = {}
    from process_metrics import TAGS  # noqa
    d['row_id'] = range(len(d)); feats_nb = np.zeros((len(d), len(FEAT))); ind = np.zeros(len(d)); outd = np.zeros(len(d))
    for v, dv in d.groupby('version'):
        idx = dict(zip(dv['name'], dv['row_id'])); gv = g[g.version == v]
        e = [(idx[s], idx[t]) for s, t in zip(gv.source, gv.target) if s in idx and t in idx]
        for s, t in e:
            outd[s] += 1; ind[t] += 1; feats_nb[s] += d[FEAT].to_numpy()[t]
    feats_nb /= np.maximum(outd, 1)[:, None]; d = d.copy()
    d[[f'nb_{f}' for f in FEAT]] = feats_nb; d['deg_in'] = np.log1p(ind); d['deg_out'] = np.log1p(outd)
    d['isolated'] = ((ind + outd) == 0).astype(float)
    d['m_E'] = ((d['new_1'] == 0) | (d['matched'] > 0)).astype(float)
    d['m_G'] = d['matched'].gt(0).astype(float)      # source retrouvé au tag (même correspondance que Git)
    d['n_hist'] = 2 - d['new_1'] - d['new_2']
    VAR = [f'd1_{f}' for f in FEAT] + [f'd2_{f}' for f in FEAT] + ['new_1', 'new_2']
    cols = {'S': FEAT, 'E': VAR + [c for c in GIT_BASE if c != 'matched'], 'G': ['deg_in', 'deg_out', 'isolated'] + [f'nb_{f}' for f in FEAT],
            'IND': ['n_hist', 'matched', 'deg_in', 'deg_out', 'isolated', 'm_E', 'm_G']}
    return d, cols


class Net(nn.Module):
    def __init__(self, dims, fusion, drop):
        super().__init__(); self.fusion = fusion
        self.enc = nn.ModuleDict({v: nn.Sequential(nn.Linear(n, 32), nn.ReLU(), nn.Dropout(drop), nn.Linear(32, 16)) for v, n in dims.items() if v != 'IND'})
        if fusion == 'gate':
            self.gate = nn.Sequential(nn.Linear(48, 32), nn.ReLU(), nn.Linear(32, 3))
        if fusion == 'adapt':
            self.gate = nn.Sequential(nn.Linear(48 + dims['IND'], 32), nn.ReLU(), nn.Linear(32, 3))
        self.head = nn.Linear(48 if fusion == 'concat' else 16, 1)

    def forward(self, X, M):
        z = [self.enc[v](X[v]) * M[:, i:i + 1] for i, v in enumerate('SEG')]
        if self.fusion == 'concat':
            return self.head(torch.cat(z, 1)).squeeze(1), torch.cat(z, 1), z, None
        if self.fusion == 'mean':
            a = M / M.sum(1, keepdim=True)
        elif self.fusion == 'gate':
            a = torch.softmax(self.gate(torch.cat(z, 1)), 1)
        else:
            s = self.gate(torch.cat(z + [X['IND']], 1)).masked_fill(M == 0, -1e9); a = torch.softmax(s, 1)
        zf = sum(a[:, i:i + 1] * z[i] for i in range(3))
        return self.head(zf).squeeze(1), zf, z, a


def supcon(z, y, tau):
    z = F.normalize(z, dim=1); s = z @ z.T / tau; n = len(y); eye = torch.eye(n, dtype=torch.bool)
    s = s.masked_fill(eye, -1e9); pos = (y[:, None] == y[None, :]) & ~eye
    logp = s - torch.logsumexp(s, 1, keepdim=True); k = pos.sum(1)
    ok = k > 0
    return -((logp * pos).sum(1)[ok] / k[ok]).mean()


def align(z, a, M, weighted):
    n = len(M); tot, w = torch.zeros(n), torch.zeros(n)
    for i, j in [(0, 1), (0, 2), (1, 2)]:
        both = (M[:, i] * M[:, j]) > 0                       # cosinus calculé seulement si les deux vues existent
        if not both.any():                                   # (sinon gradient NaN sur un vecteur nul)
            continue
        q = (a[both, i] * a[both, j]).detach() if (weighted and a is not None) else torch.ones(int(both.sum()))
        tot = tot.index_add(0, both.nonzero().squeeze(1), q * (1 - F.cosine_similarity(z[i][both], z[j][both], dim=1)))
        w = w.index_add(0, both.nonzero().squeeze(1), q)
    ok = w > 0
    return (tot[ok] / w[ok]).mean() if ok.any() else torch.zeros(())


def tensors(d, cols, rows, stats=None):
    X = {k: d.loc[rows, c].to_numpy(np.float32) for k, c in cols.items()}
    if stats is None:
        stats = {k: (v.mean(0), np.where(v.std(0) < 1e-6, 1, v.std(0))) for k, v in X.items()}
    X = {k: torch.tensor((v - stats[k][0]) / stats[k][1]) for k, v in X.items()}
    M = torch.tensor(np.c_[np.ones(rows.sum()), d.loc[rows, 'm_E'], d.loc[rows, 'm_G']], dtype=torch.float32)
    return X, M, stats


def train(cfg, hp, d, cols, tr, ev_list, seed, epochs=None):
    """Entraîne ; renvoie {époque: [probas par jeu d'évaluation]} tous les EVERY époques (ou à `epochs`)."""
    torch.manual_seed(seed); np.random.seed(seed)
    Xt, Mt, st = tensors(d, cols, tr); yt = torch.tensor(d.loc[tr, 'y'].to_numpy(), dtype=torch.float32)
    evs = [tensors(d, cols, r, st)[:2] for r in ev_list]; evs_rows = [int(r.sum()) for r in ev_list]
    net = Net({k: v.shape[1] for k, v in Xt.items()}, cfg['fusion'], hp['drop'])
    opt = torch.optim.AdamW(net.parameters(), lr=hp['lr'], weight_decay=hp['wd'])
    pw = ((1 - yt.mean()) / yt.mean()).detach(); out = {}
    todo = {epochs} if epochs else set(range(EVERY, MAX_EP + 1, EVERY)); last = None
    for ep in range(1, max(todo) + 1):
        net.train(); opt.zero_grad()
        logit, zf, z, a = net(Xt, Mt)
        loss = F.binary_cross_entropy_with_logits(logit, yt, pos_weight=pw)
        if cfg.get('l1'):
            loss = loss + cfg['l1'] * supcon(zf, yt.long(), cfg['tau'])
        if cfg.get('l2'):
            loss = loss + cfg['l2'] * align(z, a, Mt, cfg['align'] == 'pondere')
        if not torch.isfinite(loss):                         # divergence : on garde le dernier état valide
            for e in sorted(todo):                          # (score constant si aucun état valide)
                if e >= ep:
                    out[e] = last if last is not None else [np.full(r, 0.5) for r in evs_rows]
            break
        loss.backward()
        if all(torch.isfinite(q.grad).all() for q in net.parameters() if q.grad is not None):
            nn.utils.clip_grad_norm_(net.parameters(), 5.0); opt.step()
        else:
            opt.zero_grad()                                  # gradient invalide : pas de mise à jour à cette époque
        if ep in todo:
            net.eval()
            with torch.no_grad():
                cur = [torch.sigmoid(net(X, M)[0]).numpy() for X, M in evs]
                if all(np.isfinite(c).all() for c in cur):
                    last = cur
                out[ep] = last if last is not None else [np.full(len(c), 0.5) for c in cur]
    return out, net, st


VARIANTS = {
    'concat+BCE': [{'fusion': 'concat'}], 'mean+BCE': [{'fusion': 'mean'}], 'gate+BCE': [{'fusion': 'gate'}],
    'adapt+BCE': [{'fusion': 'adapt'}],
    'adapt+SupCon': [{'fusion': 'adapt', 'l1': l1, 'tau': t} for l1 in (0.05, 0.1, 0.3) for t in (0.1, 0.5)],
    'adapt+SupCon+align_fixe': 'from:adapt+SupCon:fixe', 'adapt+SupCon+align_pondere': 'from:adapt+SupCon:pondere',
}


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=10)
    a.add_argument('--tune-seeds', type=int, nargs='+', default=[1, 2]); a = a.parse_args(); torch.set_num_threads(1); t0 = time.time()
    d, cols = build(a.project); V = GA.VERS_OF[a.project]; TR, VA, TE = V[:-2], V[-2], V[-1]
    tr, va, te, fit = d.version.isin(TR), d.version == VA, d.version == TE, d.version.isin(TR + [VA])
    yv = d.loc[va, 'y'].to_numpy(); ap_ = lambda p, y: S.metric_fn('AP')(p, y, None)

    def tune(cands):
        best = None
        for cfg, hp in itertools.product(cands, HP_GRID):
            curves = [train(cfg, hp, d, cols, tr, [va], s)[0] for s in a.tune_seeds]
            for ep in curves[0]:
                v = np.mean([ap_(c[ep][0], yv) for c in curves])
                if best is None or v > best['val_AP']:
                    best = {'cfg': cfg, 'hp': hp, 'epochs': ep, 'val_AP': round(float(v), 4)}
        return best

    tuning = {}
    cache = ROOT / 'logs' / f'fusion_{a.project}_tuning_cache.json'   # reprise après interruption (réglages déjà trouvés)
    if cache.exists():
        tuning = json.loads(cache.read_text())
    for name, cands in VARIANTS.items():
        if name in tuning:
            continue
        if isinstance(cands, str):
            base = tuning['adapt+SupCon']['cfg']; kind = cands.split(':')[2]
            cands = [{**base, 'l2': l2, 'align': kind} for l2 in (0.0, 0.05, 0.1)]
        tuning[name] = tune(cands); print(f"[tune] {name}: {tuning[name]}", flush=True)
        cache.write_text(json.dumps(tuning))

    yte = d.loc[te, 'y'].to_numpy(); loc = d.loc[te, 'loc_raw'].to_numpy(); P, W = {}, {}
    for name, t in tuning.items():
        runs = []
        for s in range(100, 100 + a.seeds):
            out, net, st = train(t['cfg'], t['hp'], d, cols, fit, [te], s, t['epochs']); runs.append(out[t['epochs']][0])
            if name == 'adapt+BCE' and s == 100:       # robustesse : retrait de chaque vue au test, et poids moyens
                X, M, _ = tensors(d, cols, te, st)
                with torch.no_grad():
                    W['poids_moyens'] = net(X, M)[3].mean(0).numpy().round(3).tolist()
                    for i, v in enumerate('EG', 1):
                        M2 = M.clone(); M2[:, i] = 0; W[f'AP_sans_{v}'] = ap_(torch.sigmoid(net(X, M2)[0]).numpy(), yte)
        P[name] = np.mean(runs, 0)
    # références avec les mêmes entrées (S + E + G concaténées) : LR, ExtraTrees, Random Forest
    Xall = lambda r: d.loc[r, cols['S'] + cols['E'] + cols['G']].to_numpy(float)
    for m in ['LR', 'ET', 'RF']:
        mk, grid = CLF[m]
        p_ = max(grid, key=lambda p: ap_(mk(p, 1).fit(Xall(tr), d.loc[tr, 'y']).predict_proba(Xall(va))[:, 1], yv))
        P[f'{m} (mêmes entrées)'] = np.mean([mk(p_, s).fit(Xall(fit), d.loc[fit, 'y']).predict_proba(Xall(te))[:, 1] for s in range(100, 100 + a.seeds)], 0)
    new = d.loc[te, 'new_1'].to_numpy() == 1; iso = d.loc[te, 'isolated'].to_numpy() == 1
    rows = {k: {'AP': ap_(p, yte), 'Popt': S.metric_fn('Popt_density')(p, yte, loc),
                **{f'R@{b}': S.recall_at_loc(p / np.maximum(loc, 1), yte, loc, b / 100) for b in (10, 20, 30)},
                'AP_nouvelles': ap_(p[new], yte[new]), 'AP_anciennes': ap_(p[~new], yte[~new]),
                'AP_isolees': ap_(p[iso], yte[iso]) if yte[iso].sum() else None, 'AP_connectees': ap_(p[~iso], yte[~iso])} for k, p in P.items()}
    comp = [('mean+BCE', 'concat+BCE'), ('gate+BCE', 'concat+BCE'), ('adapt+BCE', 'gate+BCE'), ('adapt+BCE', 'mean+BCE'),
            ('adapt+SupCon', 'adapt+BCE'), ('adapt+SupCon+align_fixe', 'adapt+SupCon'), ('adapt+SupCon+align_pondere', 'adapt+SupCon'),
            ('adapt+SupCon+align_pondere', 'adapt+SupCon+align_fixe')]
    best_nn = max(VARIANTS, key=lambda k: tuning[k]['val_AP'])
    comp += [(best_nn, f'{m} (mêmes entrées)') for m in ['LR', 'ET', 'RF']]
    pairs = {f'{u} vs {v}': {m: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in S.paired_bootstrap(P[u], P[v], yte, loc, m, n=2000)]))
                             for m in ['AP', 'R@20LOC_density', 'Popt_density']} for u, v in comp}
    out = ROOT / 'results' / 'adaptive_fusion'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{a.project}_test_scores.npz', names=d.loc[te, 'name'].to_numpy(), y=yte, loc=loc, new=new, iso=iso,
                        **{k: v for k, v in P.items()})
    res = {'project': a.project, 'n_test': int(te.sum()), 'defective': int(yte.sum()), 'new': int(new.sum()), 'isolated': int(iso.sum()),
           'tuning': tuning, 'best_on_validation': best_nn, 'test': rows, 'pairs': pairs, 'robustesse_adapt': W, 'seconds': round(time.time() - t0)}
    (out / f'{a.project}.json').write_text(json.dumps(res, indent=1, default=float))
    fr = lambda x, sg=False: '—' if x is None else (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    md = [f'# Étape 4 — fusion adaptative ({a.project}, test {TE} : {te.sum()} classes, {int(yte.sum())} défectueuses ; '
          f'{int(new.sum())} nouvelles, {int(iso.sum())} isolées)', '',
          f'Meilleure variante sur la validation : **{best_nn}**. Généré par `python adaptive_fusion.py --project {a.project}`.', '',
          '| Modèle | AP | R@10 % | R@20 % | R@30 % | Popt | AP nouv. / anc. | AP isolées / connectées |', '|---|---|---|---|---|---|---|---|']
    md += [f"| {k} | {fr(r['AP'])} | {fr(r['R@10'])} | {fr(r['R@20'])} | {fr(r['R@30'])} | {fr(r['Popt'])} | {fr(r['AP_nouvelles'])} / "
           f"{fr(r['AP_anciennes'])} | {fr(r['AP_isolees'])} / {fr(r['AP_connectees'])} |" for k, r in rows.items()]
    md += ['', '| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |', '|---|---|---|---|']
    md += [f'| {c} | ' + ' | '.join(f"{fr(v[m]['diff'], True)} ({fr(v[m]['p'])})" for m in ['AP', 'R@20LOC_density', 'Popt_density']) + ' |'
           for c, v in pairs.items()]
    md += ['', f"Robustesse (adapt+BCE, graine 100) : poids moyens (S, E, G) = {W.get('poids_moyens')} ; AP sans la vue évolutive = "
           f"{fr(W.get('AP_sans_E'))}, sans la vue relationnelle = {fr(W.get('AP_sans_G'))}."]
    (ROOT / f'ADAPTIVE_FUSION_{a.project.upper()}.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))
    print(f'{round(time.time() - t0)}s')


if __name__ == '__main__':
    main()

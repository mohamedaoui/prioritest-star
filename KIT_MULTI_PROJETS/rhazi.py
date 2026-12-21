"""Étape 2 de la fiche : reproduction de Rhazi et al. (2026) sur NOS partitions chronologiques.

Rhazi, Banouar, Toure, Raghay, « Software defect prediction via contrastive similarity learning and inter-sample
attention », Science of Computer Programming 254 (2026) 103534 — Algorithme 1 et tableau 5 de l'article :
  1. projection de chaque métrique en un vecteur de dimension D = 64 (classe -> matrice F x D), LayerNorm ;
  2. attention INTER-ÉCHANTILLONS à 4 têtes : les classes forment la séquence, (1, C, F*D) ; LayerNorm ;
  3. similarité cosinus de Frobenius entre matrices de classes ;
  4. perte Cosine Embedding (marge 0,5) sur toutes les paires d'entraînement (même label -> 1 - sim ;
     labels différents -> max(0, sim - m)) ; Adam, lr 1e-3 ; SMOTE sur l'entraînement ;
  5. inférence : Z_train = f(X_train) et Z_test = f(X_test) en deux passes séparées (l'attention ne mélange jamais
     entraînement et test), Top-N voisins d'entraînement les plus similaires, vote pondéré par la similarité.

Ce qui change par rapport à l'article (et pourquoi) :
  * partitions : chronologiques (Ant 1.5 -> 1.6 -> 1.7), pas un découpage aléatoire dans une version ;
  * classes : la même fenêtre stricte que STAR et les références (mêmes classes, même ordre) ;
  * réglage : sur la validation seule, avec un budget comparable aux autres modèles (N et nombre d'époques ;
    D, têtes, marge et lr gardés à la valeur du tableau 5) ;
  * score continu : p_i = Σ_topN sim·y / Σ_topN |sim| (le vote de l'article revient à p_i > 0,5), pour pouvoir
    calculer AP et le tri sous budget p_i / LOC comme pour tous les modèles ;
  * métriques transformées par signed_log puis z-score (statistiques de l'entraînement), comme les autres modèles.

Entrées : --features static (20 métriques de la version cible) ou static+delta (+ variation depuis la version
précédente : exactement les entrées de LR / ET / mélange).

Usage : python rhazi.py --project ant [--features static|static+delta] [--seeds 10]
Sortie : results/rhazi/<project>_<features>/{tuning.json, test_scores.npz, summary.json}
"""
import argparse, itertools, json, sys, time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from imblearn.over_sampling import SMOTE
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from run_star import releases_of, signed_log  # noqa: E402
from train import load  # noqa: E402
import stats as S  # noqa: E402

N_GRID = [3, 5, 7, 9, 11, 15, 21, 31, 41, 51, 71]
EPOCH_GRID = [3, 5, 10, 25, 50, 100, 200]
SPLITS = {'camel': ('1.4', '1.6'), 'poi': ('2.5', '3.0')}   # comme retune_project.py
PAPER = {'D': 64, 'heads': 4, 'margin': 0.5, 'lr': 1e-3}


class RhaziNet(nn.Module):
    def __init__(self, F, D=64, heads=4):
        super().__init__()
        self.F, self.D = F, D
        self.w = nn.Parameter(torch.randn(F, D) * 0.1)       # projection de chaque métrique scalaire -> R^D
        self.b = nn.Parameter(torch.zeros(F, D))
        self.ln1 = nn.LayerNorm(D)
        self.att = nn.MultiheadAttention(F * D, heads, batch_first=True)
        self.ln2 = nn.LayerNorm(D)

    def forward(self, x):                                      # x : (C, F) -> (C, F*D), une matrice F x D par classe
        C = x.shape[0]
        e = self.ln1(x[:, :, None] * self.w + self.b)          # (C, F, D)
        s = e.reshape(1, C, self.F * self.D)                   # les classes forment la séquence
        o, _ = self.att(s, s, s, need_weights=False)
        return self.ln2(o.reshape(C, self.F, self.D)).reshape(C, -1)


def frob_cos(a, b):
    return nn.functional.normalize(a, dim=1) @ nn.functional.normalize(b, dim=1).T


def cosine_embedding_loss(z, y, m):
    s = frob_cos(z, z); same = (y[:, None] == y[None, :]).float()
    off = 1 - torch.eye(len(y))
    loss = same * (1 - s) + (1 - same) * torch.clamp(s - m, min=0)
    return (loss * off).sum() / off.sum()


def vote(z_pool, y_pool, z_q, N):
    s = frob_cos(z_q, z_pool).numpy(); idx = np.argsort(-s, axis=1)[:, :N]; v = np.take_along_axis(s, idx, 1)
    return (v * y_pool[idx]).sum(1) / np.abs(v).sum(1).clip(1e-9)


def features(d, kind):
    x = d['x'].numpy()
    return x[:, -1] if kind == 'static' else np.c_[x[:, -1], x[:, -1] - x[:, -2]]


def zfit(X):
    mu, sd = X.mean(0), X.std(0); return mu, np.where(sd < 1e-9, 1, sd)


def train_and_score(Xtr, ytr, Xq_list, N_list, epochs_list, seed):
    """Entraîne sur (Xtr, ytr) avec SMOTE ; renvoie {(N, ep): [scores pour chaque Xq]} aux époques demandées."""
    torch.manual_seed(seed); np.random.seed(seed)
    mu, sd = zfit(Xtr); Xtr = (Xtr - mu) / sd; Xq_list = [(X - mu) / sd for X in Xq_list]
    k = int(min(5, ytr.sum() - 1, (1 - ytr).sum() - 1))
    Xs, ys = SMOTE(k_neighbors=max(1, k), random_state=seed).fit_resample(Xtr, ytr)
    Xs_t, ys_t = torch.tensor(Xs, dtype=torch.float32), torch.tensor(ys)
    net = RhaziNet(Xs.shape[1], PAPER['D'], PAPER['heads'])
    opt = torch.optim.Adam(net.parameters(), lr=PAPER['lr'])
    out, todo = {}, sorted(set(epochs_list))
    for ep in range(1, max(todo) + 1):
        net.train(); opt.zero_grad()
        cosine_embedding_loss(net(Xs_t), ys_t, PAPER['margin']).backward(); opt.step()
        if ep in todo:
            net.eval()
            with torch.no_grad():
                zp = net(Xs_t); zq = [net(torch.tensor(X, dtype=torch.float32)) for X in Xq_list]
            for N in N_list:
                out[(N, ep)] = [vote(zp, ys, z, N) for z in zq]
    return out


def metrics(p, y, loc):
    d = p / np.maximum(loc, 1); pred = (p > 0.5).astype(int)
    from sklearn.metrics import accuracy_score, f1_score
    return {'AP': S.metric_fn('AP')(p, y, loc), 'Popt_density': S.metric_fn('Popt_density')(p, y, loc),
            **{f'R@{b}LOC_density': S.recall_at_loc(d, y, loc, b / 100) for b in (10, 20, 30)},
            'accuracy': accuracy_score(y, pred), 'F1_defective': f1_score(y, pred, zero_division=0),
            'F1_weighted': f1_score(y, pred, average='weighted', zero_division=0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project', default='ant'); ap.add_argument('--features', default='static', choices=['static', 'static+delta'])
    ap.add_argument('--seeds', type=int, default=10); ap.add_argument('--tune-seeds', type=int, nargs='+', default=[1, 2, 3])
    ap.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args(); torch.set_num_threads(2); t0 = time.time()
    load_ = lambda v: {**(d := load(ROOT / 'data' / a.project / f'{a.project}-{v}.npz', 'cpu')), 'x': signed_log(d['x'])}
    out = ROOT / 'results' / 'rhazi' / f'{a.project}_{a.features.replace("+", "_")}'; out.mkdir(parents=True, exist_ok=True)
    grid = {}
    if a.project in SPLITS:
        # 1'. pas de version de validation (Camel, POI) : 3 plis stratifiés DANS la version d'entraînement,
        #     exactement comme retune_project.py pour STAR et les références (graine des plis = 0, graine du réseau = 1)
        tr, te = SPLITS[a.project]; d0 = load_(tr)
        Xtr, ytr = features(d0, a.features), d0['y'].numpy().astype(int)
        for i, j in StratifiedKFold(3, shuffle=True, random_state=0).split(np.zeros(len(ytr)), ytr):
            for key, (pv,) in train_and_score(Xtr[i], ytr[i], [Xtr[j]], N_GRID, EPOCH_GRID, 1).items():
                grid.setdefault(key, []).append(S.metric_fn('AP')(pv, ytr[j], None))
        Xv, yv = Xtr[:0], ytr[:0]
    else:
        # 1. réglage sur la version de validation (le test n'est pas chargé)
        tr, val, te = releases_of(a.project); data = {v: load_(v) for v in (tr, val)}
        Xtr, ytr = features(data[tr], a.features), data[tr]['y'].numpy().astype(int)
        Xv, yv = features(data[val], a.features), data[val]['y'].numpy().astype(int)
        for s in a.tune_seeds:
            for key, (pv,) in train_and_score(Xtr, ytr, [Xv], N_GRID, EPOCH_GRID, s).items():
                grid.setdefault(key, []).append(S.metric_fn('AP')(pv, yv, None))
    best = max(grid, key=lambda k: np.mean(grid[k]))
    tuning = {'N': best[0], 'epochs': best[1], 'val_AP': round(float(np.mean(grid[best])), 4), 'paper_fixed': PAPER,
              'grid_val_AP': {f'N={k[0]},ep={k[1]}': round(float(np.mean(v)), 4) for k, v in sorted(grid.items())}}
    print(f"[tune] {a.project} {a.features}: N={best[0]} epochs={best[1]} val AP={tuning['val_AP']}", flush=True)
    (out / 'tuning.json').write_text(json.dumps(tuning, indent=1))

    # 2. réentraînement sur entraînement (+ validation pour Ant), 10 graines ; 3. évaluation unique sur le test
    dt = load_(te); Xte = features(dt, a.features); y = dt['y'].numpy().astype(int); loc = dt['loc']
    Xall = np.concatenate([Xtr, Xv]); yall = np.concatenate([ytr, yv])
    runs = [train_and_score(Xall, yall, [Xte], [best[0]], [best[1]], 100 + i)[best][0] for i in range(a.seeds)]
    prob = np.mean(runs, 0)
    per_seed = [metrics(r, y, loc) for r in runs]
    res = {'project': a.project, 'features': a.features, 'test_release': te, 'n': int(len(y)), 'defective': int(y.sum()),
           'tuning': tuning, 'ensemble': metrics(prob, y, loc),
           'per_seed_mean': {k: float(np.mean([r[k] for r in per_seed])) for k in per_seed[0]},
           'per_seed_std': {k: float(np.std([r[k] for r in per_seed], ddof=1)) for k in per_seed[0]},
           'seconds': round(time.time() - t0, 1)}
    np.savez_compressed(out / 'test_scores.npz', ids=dt['ids'], y=y, loc=loc, prob_Rhazi=prob, runs=np.array(runs))
    (out / 'summary.json').write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: round(v, 4) for k, v in res['ensemble'].items()}), f"({res['seconds']}s)", flush=True)


if __name__ == '__main__':
    main()

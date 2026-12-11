"""Étape 3c de la fiche (§3) : le graphe d'imports apporte-t-il plus que des descripteurs simples ?

Mêmes classes (fenêtres strictes), mêmes partitions que STAR. Quatre niveaux, comme le demande la fiche :
  sans graphe        T0 (20 métriques) pour LR / ExtraTrees ; A2 (TCN seul) pour le réseau ;
  descripteurs       T0 + degré entrant, degré sortant, classe isolée, moyenne des métriques des classes importées ;
  GraphSAGE réel     A3 (TCN + GraphSAGE, configuration déjà réglée sans le test) ;
  graphe réordonné   mêmes modèles, mais arêtes permutées par échanges qui CONSERVENT les degrés entrant et sortant
                     de chaque classe (seul change « qui importe qui ») ; les descripteurs simples ne changent donc pas,
                     sauf la moyenne des voisins.
Si le GraphSAGE réel ne bat pas le graphe réordonné, le gain éventuel vient des degrés (la connectivité), pas de la
structure fine du graphe.
Ant : entraînement 1.5 + 1.6 (deux graphes réunis sans arête entre eux), test 1.7 ; Camel : 1.4 -> 1.6.
10 graines ; probabilité moyenne ; écarts appariés (bootstrap sur les classes).

Usage : python graph_test.py --project ant  ->  results/graph_test/<projet>.json + GRAPH_TEST_<PROJET>.md
"""
import argparse, json, sys, time
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from run_star import signed_log, score_of  # noqa: E402
from retune_project import fit  # noqa: E402
from tcn_vs_deltas import CLF  # noqa: E402
from train import load  # noqa: E402
import stats as S  # noqa: E402

SPLITS = {'ant': (['1.5', '1.6'], '1.7', 'results/phase1/ant/tuning.json', ['1.5'], '1.6'),
          'camel': (['1.4'], '1.6', 'results/retune/camel_tuning.json', None, None)}
METS = ['AP', 'R@20LOC_density', 'Popt_density']


def merge(ds):
    off = np.cumsum([0] + [len(d['y']) for d in ds[:-1]])
    return {'x': torch.cat([d['x'] for d in ds]), 'y': torch.cat([d['y'] for d in ds]),
            'edges': torch.cat([d['edges'] + int(o) for d, o in zip(ds, off)], 0), 'loc': np.concatenate([d['loc'] for d in ds]),
            'ids': np.concatenate([d['ids'] for d in ds])}


def rewire(edges, n, seed, factor=10):
    """Échanges d'arêtes dirigées (a->b, c->d) -> (a->d, c->b) : degrés entrant et sortant conservés."""
    rng = np.random.default_rng(seed); e = edges.numpy().copy(); E = len(e)   # [E, 2] : source importe cible
    if E < 2:
        return edges
    have = set(map(tuple, e))
    for _ in range(factor * E):
        i, j = rng.integers(E, size=2)
        (a, b), (c, d) = e[i], e[j]
        if a == d or c == b or (a, d) in have or (c, b) in have or i == j:
            continue
        have -= {(a, b), (c, d)}; have |= {(a, d), (c, b)}; e[i] = (a, d); e[j] = (c, b)
    return torch.as_tensor(e)


def descriptors(d, edges):
    x = d['x'][:, -1].numpy(); n = len(x); src, dst = edges.numpy().T if edges.numel() else (np.zeros(0, int), np.zeros(0, int))
    outd = np.bincount(src, minlength=n); ind = np.bincount(dst, minlength=n)
    nb = np.zeros_like(x); np.add.at(nb, src, x[dst]); nb = nb / np.maximum(outd, 1)[:, None]
    return np.c_[x, np.log1p(ind), np.log1p(outd), ((ind + outd) == 0).astype(float), nb]


def main():
    a = argparse.ArgumentParser(); a.add_argument('--project', default='ant'); a.add_argument('--seeds', type=int, default=10)
    a = a.parse_args(); torch.set_num_threads(2); t0 = time.time()
    trv, tev, tun, tune_tr, tune_va = SPLITS[a.project]; T = json.loads((ROOT / tun).read_text())
    ld = lambda v: {**(d := load(ROOT / 'data' / a.project / f'{a.project}-{v}.npz', 'cpu')), 'x': signed_log(d['x'])}
    dtr = merge([ld(v) for v in trv]); dte = ld(tev); ytr = dtr['y'].numpy().astype(int)
    y = dte['y'].numpy().astype(int); loc = dte['loc'].astype(float)

    # réglage des classifieurs tabulaires sur les descripteurs réels (validation Ant 1.6, ou 3 plis pour Camel)
    if tune_tr:
        dv_tr, dv_va = merge([ld(v) for v in tune_tr]), ld(tune_va)
        Xa, Xb = descriptors(dv_tr, dv_tr['edges']), descriptors(dv_va, dv_va['edges'])
        ya, yb = dv_tr['y'].numpy().astype(int), dv_va['y'].numpy().astype(int)
        best = {m: max(CLF[m][1], key=lambda p: S.metric_fn('AP')(CLF[m][0](p, 1).fit(Xa, ya).predict_proba(Xb)[:, 1], yb, None))
                for m in ['LR', 'ET']}
    else:
        from sklearn.model_selection import StratifiedKFold
        Xd = descriptors(dtr, dtr['edges']); fo = list(StratifiedKFold(3, shuffle=True, random_state=0).split(Xd, ytr))
        best = {m: max(CLF[m][1], key=lambda p: np.mean([S.metric_fn('AP')(CLF[m][0](p, 1).fit(Xd[i], ytr[i]).predict_proba(Xd[j])[:, 1], ytr[j], None)
                                                        for i, j in fo])) for m in ['LR', 'ET']}
    runs = {k: [] for k in ['LR|sans', 'LR|desc', 'LR|desc_reord', 'ET|sans', 'ET|desc', 'ET|desc_reord', 'A2', 'A3', 'A3_reord']}
    allm = torch.ones(len(ytr), dtype=torch.bool)
    for s in range(100, 100 + a.seeds):
        etr_r, ete_r = rewire(dtr['edges'], len(ytr), s), rewire(dte['edges'], len(y), s + 7)
        for m in ['LR', 'ET']:
            mk = lambda: CLF[m][0](best[m], s)
            runs[f'{m}|sans'].append(mk().fit(dtr['x'][:, -1].numpy(), ytr).predict_proba(dte['x'][:, -1].numpy())[:, 1])
            runs[f'{m}|desc'].append(mk().fit(descriptors(dtr, dtr['edges']), ytr).predict_proba(descriptors(dte, dte['edges']))[:, 1])
            runs[f'{m}|desc_reord'].append(mk().fit(descriptors(dtr, etr_r), ytr).predict_proba(descriptors(dte, ete_r))[:, 1])
        for name, key, etr, ete in [('A2', 'A2_TCN_BCE', dtr['edges'], dte['edges']), ('A3', 'A3_graph_classic_fusion_BCE', dtr['edges'], dte['edges']),
                                    ('A3_reord', 'A3_graph_classic_fusion_BCE', etr_r, ete_r)]:
            t = T[key]; net, _ = fit(t['cfg'], t['hp'], {**dtr, 'edges': etr}, allm, t['epochs'], s)
            with torch.no_grad():
                runs[name].append(score_of(net(dte['x'], ete), t['cfg']).numpy())
        print('graine', s, round(time.time() - t0), 's', flush=True)
    P = {k: np.mean(v, 0) for k, v in runs.items()}
    rows = {k: {'AP': S.metric_fn('AP')(p, y, loc), 'R@20': S.recall_at_loc(p / np.maximum(loc, 1), y, loc, .2),
                'Popt': S.metric_fn('Popt_density')(p, y, loc)} for k, p in P.items()}
    comp = [('LR|desc', 'LR|sans'), ('LR|desc', 'LR|desc_reord'), ('ET|desc', 'ET|sans'), ('ET|desc', 'ET|desc_reord'),
            ('A3', 'A2'), ('A3', 'A3_reord'), ('A3_reord', 'A2')]
    pairs = {f'{u} vs {v}': {m: dict(zip(['diff', 'lo', 'hi', 'p'], [round(x, 4) for x in S.paired_bootstrap(P[u], P[v], y, loc, m, n=2000)]))
                             for m in METS} for u, v in comp}
    out = ROOT / 'results' / 'graph_test'; out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / f'{a.project}_test_scores.npz', ids=dte['ids'], y=y, loc=loc, **{k.replace('|', '__'): v for k, v in P.items()})
    (out / f'{a.project}.json').write_text(json.dumps({'tuning': best, 'test': rows, 'pairs': pairs, 'seconds': round(time.time() - t0)}, indent=1))
    fr = lambda x, sg=False: (f'{x:+.3f}' if sg else f'{x:.3f}').replace('.', ',')
    md = [f'# Étape 3c — graphe d\'imports contre descripteurs simples ({a.project}, test {tev} : {len(y)} classes, {int(y.sum())} défectueuses)', '',
          f'Généré par `python graph_test.py --project {a.project}`. « reord » : arêtes permutées en conservant les degrés.', '',
          '| Modèle | AP | R@20 % LOC | Popt |', '|---|---|---|---|']
    md += [f"| {k} | {fr(r['AP'])} | {fr(r['R@20'])} | {fr(r['Popt'])} |" for k, r in rows.items()]
    md += ['', '| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |', '|---|---|---|---|']
    md += [f'| {c} | ' + ' | '.join(f"{fr(v[m]['diff'], True)} ({fr(v[m]['p'])})" for m in METS) + ' |' for c, v in pairs.items()]
    (ROOT / f'GRAPH_TEST_{a.project.upper()}.md').write_text('\n'.join(md) + '\n', encoding='utf-8'); print('\n'.join(md))


if __name__ == '__main__':
    main()

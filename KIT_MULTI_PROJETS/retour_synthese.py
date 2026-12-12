"""Synthèse du retour de l'encadrante pour le rapport : fusionne results/retour_b (Camel en parallèle), puis
calcule les tableaux du rapport -> results/retour/synthese.json.  Usage : python retour_synthese.py"""
import json
from pathlib import Path
import numpy as np
import retour_encadrante as R

O, B = R.ROOT / 'results' / 'retour', R.ROOT / 'results' / 'retour_b'


def merge():
    for f in B.glob('*.json'):
        p = f.stem; a = json.loads((O / f.name).read_text()); b = json.loads(f.read_text())
        za = dict(np.load(O / f'{p}.npz', allow_pickle=True)); zb = dict(np.load(B / f'{p}.npz', allow_pickle=True))
        for c in ('P1+P2+P3-cc', 'P1+P2+P3-both'):
            if c in b['configs']:
                a['configs'][c] = b['configs'][c]
                for k, v in zb.items():
                    if k.startswith(c + '__'):
                        za[k] = v
        (O / f.name).write_text(json.dumps(a, indent=1, default=float)); np.savez_compressed(O / f'{p}.npz', **za)


def main():
    if B.exists():
        merge()
    out = {'dev': {}, 'reserved': {}, 'budget': {}}
    for p in R.VERS_OF:
        f = O / f'{p}.json'
        if not f.exists():
            continue
        res = json.loads(f.read_text()); z = dict(np.load(O / f'{p}.npz', allow_pickle=True))
        y, loc, new = z['y'].astype(int), z['loc'].astype(float), z['new'].astype(bool)
        dt = R.table(p); dt = dt[dt.version == R.VERS_OF[p][-1]].set_index('name').loc[z['names']]
        real = new & (dt['first_commit_days'] <= dt['window_days']).to_numpy() & (dt['matched'] > 0).to_numpy()
        rows = {k: R.metrics_of(v, y, loc, new, real) for k, v in z.items() if '__' in k}
        val = {c: v['fusion']['val_AP'] for c, v in res['configs'].items()}
        out['dev' if p in R.DEV else 'reserved'][p] = {'val_fusion': val, 'test': {k: {m: (None if r[m] is None else round(float(r[m]), 4))
                                                       for m in ('AP', 'R@20', 'LOC@20', 'Popt', 'AP_nouv', 'AP_anc', 'AP_vraies')} for k, r in rows.items()},
                                                       'n_real_new': int(real.sum())}
        for k in ('R0__LR', 'R0__ET', 'R0__Fusion', 'ref__ManualUp', 'ref__CBS+', 'ref__EALR', 'ref__LR-AutoSpearman'):
            if k in rows:
                out['budget'].setdefault(k, {})[p] = {b: round(float(rows[k][f'R@{b}']), 4) for b in (10, 20, 30)}
    dv = out['dev']
    if all(p in dv for p in R.DEV):
        cf = [c for c in dv['ant']['val_fusion'] if c in dv['camel']['val_fusion'] and '+' not in c.replace('P1+P2', 'P').replace('+P3', '') or c in R.CONFIGS]
        out['choice'] = {c: round((dv['ant']['val_fusion'][c] + dv['camel']['val_fusion'][c]) / 2, 4) for c in R.CONFIGS
                         if c in dv['ant']['val_fusion'] and c in dv['camel']['val_fusion']}
        out['chosen'] = max(out['choice'], key=out['choice'].get)
    rs = out['reserved']
    out['reserved_mean_delta'] = {m: {met: round(float(np.mean([rs[p]['test'][f'P1+P2+P3-both__{m}'][met] - rs[p]['test'][f'R0__{m}'][met] for p in rs])), 4)
                                      for met in ('AP', 'R@20')} for m in ('Fusion', 'LR', 'ET')}
    out['budget_mean'] = {k: {b: round(float(np.mean([v[b] for v in d.values()])), 4) for b in (10, 20, 30)} for k, d in out['budget'].items()}
    (O / 'synthese.json').write_text(json.dumps(out, indent=1)); print(json.dumps({k: out.get(k) for k in ('choice', 'chosen', 'reserved_mean_delta', 'budget_mean')}, indent=1))


if __name__ == '__main__':
    main()

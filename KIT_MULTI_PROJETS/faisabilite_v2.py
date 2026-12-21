"""Retour du 21/12, point 3 : test de faisabilité refait, plus solide, sur les 22 paires de versions consécutives.

Règles fixées AVANT toute exécution (ce fichier est commité avant de tourner) :
  * Paires : les 22 paires A -> B de faisabilite.py (8 projets). Pour B : entraînement sur A et toutes les versions
    antérieures du projet, prédiction de toutes les classes de B. Entrées R0 + label précédent (etape6.represent).
  * Référence par défaut : LR20 = régression logistique sur les 20 métriques (log signé), C = 0,01 (comme au run final).
  * Sources, mesurées SÉPARÉMENT, chacune ajoutée aux 20 métriques :
      VER  = versions : variations entre versions (d1_*, d2_*), new_1, new_2 et label de la version précédente ;
      GIT  = Git : activité et auteurs (GIT_ACT + GIT_DEV) ;
      GRA  = graphe et co-modification : graphe d'imports (IMPG) + co-modification (GIT_CC).
    Modèle d'une source s : M_s = moyenne des rangs de LR (C = 0,003) et ET (min_samples_leaf = 10, 5 graines
    100–104), réglages de la configuration figée du 21/12. Gain de s sur une paire = métrique(M_s) − métrique(LR20),
    pour l'AP et le R@20 (ordre score / LOC, γ = 1).
  * Règle prudente pour prédire B (paire k d'un projet) :
      - historique H = paires du MÊME projet déjà étiquetées avant B (paires k' < k ; leur version B' est ≤ A) ;
      - pour chaque source s, IC 95 % du gain moyen d'AP sur H par bootstrap (1 000 tirages, classes rééchantillonnées
        dans chaque paire, graine 0) ; s est retenue si la borne basse de l'IC est > 0 ET si le gain moyen d'AP et le
        gain moyen de R@20 sur H sont tous deux ≥ 0 ;
      - poids : LR20 = 1 ; source retenue : w_s = min(3, gain moyen d'AP / écart-type bootstrap) ;
      - score de B = moyenne pondérée des rangs (dans B) de LR20 et des M_s retenues ; sans historique ou sans source
        retenue : LR20.
    Variante de sensibilité (rapportée, non décisive) : H = toutes les paires, tous projets, dont la version B' est
    sortie au plus tard à la date de A.
  * Comparaison : règle contre LR20 et contre ET3 (ET sur S + E + G, min_samples_leaf = 10, 5 graines) sur les 22
    paires : moyennes d'AP et de R@20, écart moyen avec IC 95 % (bootstrap stratifié par paire, 2 000 tirages, graine 0)
    et nombre de paires où l'écart est > 0.
  * Mesures sans labels qui ne dépendent pas de la durée de la fenêtre (descriptives) :
      KS : statistique de Kolmogorov–Smirnov entre A et B des PARTS d'activité de chaque classe (commits, lignes
           ajoutées, lignes supprimées de la classe / total de la version), classes avec historique ; moyenne et max ;
      rapport d'activité : log(part des classes modifiées dans la fenêtre de B / même part pour A).
    Spearman de chacune avec le gain de chaque source.
  * Critère fixé d'avance : si la règle prudente (H = même projet) ne fait pas au moins aussi bien que LR20 sur les
    22 paires, c'est-à-dire si l'écart moyen d'AP OU l'écart moyen de R@20 avec LR20 est < 0, on arrête cette piste.

Correction d'implémentation après une première exécution (documentée, règles inchangées) : sans source retenue,
la règle renvoie les probabilités de LR20 elles-mêmes, et non leurs rangs. Résultats d'avant la correction gardés dans
results/faisabilite_v2/*_avant_correction.*.

Usage : python faisabilite_v2.py -> results/faisabilite_v2/{paires.csv, resultats.json}, FAISABILITE_V2.md
"""
import json, sys, warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, rankdata, spearmanr

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
warnings.filterwarnings('ignore')
import etape6 as E6  # noqa: E402
import retour_encadrante as RE  # noqa: E402
import final_config as FC  # noqa: E402

OUT = ROOT / 'results' / 'faisabilite_v2'
PROJ = ['ant', 'camel', 'xalan', 'xerces', 'poi', 'synapse', 'velocity', 'log4j']
CFG = json.load(open(ROOT / 'results' / 'final' / 'config_final.json'))
ACT = ['commits', 'added', 'deleted']


def sources(cols):
    E = cols['E']
    ver = [c for c in E if c.startswith(('d1_', 'd2_'))] + ['new_1', 'new_2', 'prev_bug']
    return {'VER': ver, 'GIT': RE.GIT_ACT + RE.GIT_DEV, 'GRA': RE.IMPG + RE.GIT_CC}


def prank(s):
    return rankdata(s) / len(s)


def mets(s, y, loc):
    return {'AP': RE.ap_(s, y), 'R@20': RE.budget(s, y, np.maximum(loc, 1), .2)[0]}


def shift(dA, dB):
    a, b = dA[dA.matched > 0], dB[dB.matched > 0]
    ks = [ks_2samp(a[c] / max(a[c].sum(), 1), b[c] / max(b[c].sum(), 1)).statistic for c in ACT]
    act = lambda d: max((d.commits > 0).mean(), 1e-3)
    return {'ks_moy': float(np.mean(ks)), 'ks_max': float(np.max(ks)), 'log_rapport_activite': float(np.log(act(dB) / act(dA)))}


def run_pairs():
    rows, keep = [], {}
    for p in PROJ:
        V = RE.VERS_OF[p]; d0 = FC.add_prev(RE.table(p), V); d, cols = E6.represent(d0, ('prev_bug',))
        y = d.y.to_numpy(); src = sources(cols); X20 = d[RE.FEAT].to_numpy(float)
        X3 = d[cols['S'] + cols['E'] + cols['G']].to_numpy(float)
        for i in range(1, len(V)):
            A, B = V[i - 1], V[i]; tr = d.version.isin(V[:i]).to_numpy(); te = (d.version == B).to_numpy()
            loc = d.loc_raw.to_numpy()[te]; yt = y[te]
            S = {'LR20': FC.fit_lr(0.01, X20[tr], y[tr], X20[te]),
                 'ET3': FC.fit_et(CFG['ET3_min_samples_leaf'], X3[tr], y[tr], X3[te])}
            for s, c in src.items():
                X = d[RE.FEAT + c].to_numpy(float)
                pl = FC.fit_lr(CFG['LR3_C'], X[tr], y[tr], X[te]); pe = FC.fit_et(CFG['ET3_min_samples_leaf'], X[tr], y[tr], X[te])
                S[s] = (prank(pl) + prank(pe)) / 2
            key = f'{p}|{A}->{B}'; keep[key] = {'y': yt, 'loc': loc, **S}
            r = {'projet': p, 'paire': f'{A}->{B}', 'k': i, 'date_A': str(d[d.version == A].release_date.iloc[0])[:10],
                 'date_B': str(d[d.version == B].release_date.iloc[0])[:10], 'n_B': int(te.sum())}
            base = mets(S['LR20'], yt, loc)
            for m in ('LR20', 'ET3', 'VER', 'GIT', 'GRA'):
                mm = mets(S[m], yt, loc); r[f'AP_{m}'], r[f'R20_{m}'] = mm['AP'], mm['R@20']
            for s in src:
                r[f'gAP_{s}'], r[f'gR20_{s}'] = r[f'AP_{s}'] - base['AP'], r[f'R20_{s}'] - base['R@20']
            r.update(shift(d0[d0.version == A], d0[d0.version == B])); rows.append(r)
            print(key, {k: round(v, 3) for k, v in r.items() if isinstance(v, float)}, flush=True)
    return pd.DataFrame(rows), keep


def boot_gain(H, keep, s, rng, n=1000):
    """Gains moyens (AP, R@20) sur les paires H, et distribution bootstrap du gain moyen d'AP."""
    gA = np.mean([mets(keep[h][s], keep[h]['y'], keep[h]['loc'])['AP'] - mets(keep[h]['LR20'], keep[h]['y'], keep[h]['loc'])['AP'] for h in H])
    gR = np.mean([mets(keep[h][s], keep[h]['y'], keep[h]['loc'])['R@20'] - mets(keep[h]['LR20'], keep[h]['y'], keep[h]['loc'])['R@20'] for h in H])
    bs = []
    for _ in range(n):
        v = []
        for h in H:
            k = keep[h]; i = rng.integers(0, len(k['y']), len(k['y']))
            if k['y'][i].sum() == 0:
                continue
            v.append(RE.ap_(k[s][i], k['y'][i]) - RE.ap_(k['LR20'][i], k['y'][i]))
        if v:
            bs.append(np.mean(v))
    return gA, gR, np.array(bs)


def rule(t, keep, mode):
    rng = np.random.default_rng(0); out = {}
    for r in t.itertuples():
        key = f'{r.projet}|{r.paire}'
        if mode == 'projet':
            H = [f'{q.projet}|{q.paire}' for q in t.itertuples() if q.projet == r.projet and q.k < r.k]
        else:
            H = [f'{q.projet}|{q.paire}' for q in t.itertuples() if q.date_B <= r.date_A and f'{q.projet}|{q.paire}' != key]
        k = keep[key]; num, den, kept = prank(k['LR20']), 1.0, {}
        for s in ('VER', 'GIT', 'GRA'):
            if not H:
                break
            gA, gR, bs = boot_gain(H, keep, s, rng)
            lo = np.percentile(bs, 2.5) if len(bs) else -1
            if lo > 0 and gA >= 0 and gR >= 0:
                w = float(min(3.0, gA / max(bs.std(), 1e-9))); kept[s] = round(w, 3)
                num = num + w * prank(k[s]); den += w
        # Correction (22/12, avant de relancer) : sans source retenue, la règle renvoie EXACTEMENT LR20 (ses probabilités),
        # pas ses rangs — l'ordre « score / LOC » des rangs n'est pas celui des probabilités et changeait le R@20 à tort.
        sc = num / den if kept else k['LR20']; m = mets(sc, k['y'], k['loc'])
        out[key] = {'sources': kept, 'n_hist': len(H), 'AP': m['AP'], 'R@20': m['R@20'], 'score': sc}
    return out


def compare(t, keep, R, ref):
    rng = np.random.default_rng(0); keys = [f'{r.projet}|{r.paire}' for r in t.itertuples()]; res = {}
    for q in ('AP', 'R@20'):
        diff = [R[k][q] - mets(keep[k][ref], keep[k]['y'], keep[k]['loc'])[q] for k in keys]; bd = []
        for _ in range(2000):
            v = []
            for k in keys:
                z = keep[k]; i = rng.integers(0, len(z['y']), len(z['y']))
                if z['y'][i].sum() == 0:
                    continue
                v.append(mets(R[k]['score'][i], z['y'][i], z['loc'][i])[q] - mets(z[ref][i], z['y'][i], z['loc'][i])[q])
            bd.append(np.mean(v))
        res[q] = {'diff': float(np.mean(diff)), 'ci95': [float(x) for x in np.percentile(bd, [2.5, 97.5])],
                  'n_pos': int(sum(x > 0 for x in diff)), 'n': len(keys)}
    return res


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    t, keep = run_pairs(); t.to_csv(OUT / 'paires.csv', index=False)
    res = {}
    for mode in ('projet', 'chrono_tous_projets'):
        R = rule(t, keep, mode)
        res[mode] = {'par_paire': {k: {'sources': v['sources'], 'n_hist': v['n_hist'], 'AP': v['AP'], 'R@20': v['R@20']} for k, v in R.items()},
                     'moyennes': {'regle': {q: float(np.mean([v[q] for v in R.values()])) for q in ('AP', 'R@20')},
                                  'LR20': {'AP': float(t.AP_LR20.mean()), 'R@20': float(t.R20_LR20.mean())},
                                  'ET3': {'AP': float(t.AP_ET3.mean()), 'R@20': float(t.R20_ET3.mean())}},
                     'contre_LR20': compare(t, keep, R, 'LR20'), 'contre_ET3': compare(t, keep, R, 'ET3')}
        print(mode, json.dumps({k: res[mode][k] for k in ('moyennes', 'contre_LR20', 'contre_ET3')}), flush=True)
    c = res['projet']['contre_LR20']
    res['critere'] = {'ecart_AP>=0': c['AP']['diff'] >= 0, 'ecart_R20>=0': c['R@20']['diff'] >= 0,
                      'continuer': bool(c['AP']['diff'] >= 0 and c['R@20']['diff'] >= 0)}
    res['spearman_decalage'] = {f'{g}_{s}': float(spearmanr(t[x], t[f'{g}_{s}']).correlation)
                                for s in ('VER', 'GIT', 'GRA') for g in ('gAP', 'gR20') for x in ['ks_moy'] if True}
    res['spearman_decalage'] = {f'{x}~{g}_{s}': float(spearmanr(t[x], t[f'{g}_{s}']).correlation)
                                for x in ('ks_moy', 'ks_max', 'log_rapport_activite') for s in ('VER', 'GIT', 'GRA') for g in ('gAP', 'gR20')}
    json.dump(res, open(OUT / 'resultats.json', 'w'), indent=1, default=float)
    report(t, res)


def report(t, res):
    f = lambda x: f'{x:.3f}'.replace('.', ','); s = lambda x: f'{x:+.3f}'.replace('.', ',')
    c = res['projet']; L = ['# Test de faisabilité v2 : gains par source et règle prudente (22 paires)', '',
        'Règles commitées avant exécution (`faisabilite_v2.py`). Gain d\'une source = métrique de la moyenne des rangs LR + ET '
        'sur les 20 métriques + cette source, moins la LR sur les 20 métriques (réglages de la configuration figée, ET à 5 graines).', '',
        '## Règle prudente (historique = paires antérieures du même projet)', '',
        '| | AP moyenne | R@20 moyen |', '|---|---|---|']
    for k, lab in (('regle', 'Règle prudente'), ('LR20', 'LR 20 métriques'), ('ET3', 'ET3')):
        L.append(f"| {lab} | {f(c['moyennes'][k]['AP'])} | {f(c['moyennes'][k]['R@20'])} |")
    L += ['', '| Écart de la règle | AP : écart [IC 95 %], paires > 0 | R@20 : écart [IC 95 %], paires > 0 |', '|---|---|---|']
    for ref in ('LR20', 'ET3'):
        a, b = c[f'contre_{ref}']['AP'], c[f'contre_{ref}']['R@20']
        L.append(f"| contre {ref} | {s(a['diff'])} [{s(a['ci95'][0])} ; {s(a['ci95'][1])}], {a['n_pos']}/{a['n']} | {s(b['diff'])} [{s(b['ci95'][0])} ; {s(b['ci95'][1])}], {b['n_pos']}/{b['n']} |")
    v = res['chrono_tous_projets']
    L += ['', f"Variante de sensibilité (historique = toutes les paires déjà étiquetées, tous projets) : AP {f(v['moyennes']['regle']['AP'])}, "
          f"R@20 {f(v['moyennes']['regle']['R@20'])} ; écart d'AP avec LR20 {s(v['contre_LR20']['AP']['diff'])}, de R@20 {s(v['contre_LR20']['R@20']['diff'])}.", '',
          f"**Critère fixé d'avance : {'continuer' if res['critere']['continuer'] else 'arrêter cette piste'}** "
          f"(écart d'AP avec LR20 {s(c['contre_LR20']['AP']['diff'])}, écart de R@20 {s(c['contre_LR20']['R@20']['diff'])}).", '',
          '## Gains par source et par paire (AP / R@20), sources retenues par la règle', '',
          '| Projet | Paire | LR20 AP | VER | GIT | GRA | Retenues (poids) | KS moy | log activité B/A |', '|---|---|---|---|---|---|---|---|---|']
    for r in t.itertuples():
        kk = f'{r.projet}|{r.paire}'; ret = c['par_paire'][kk]['sources']
        L.append(f"| {r.projet} | {r.paire} | {f(r.AP_LR20)} | {s(r.gAP_VER)} / {s(r.gR20_VER)} | {s(r.gAP_GIT)} / {s(r.gR20_GIT)} | "
                 f"{s(r.gAP_GRA)} / {s(r.gR20_GRA)} | {', '.join(f'{k} ({str(w).replace('.', ',')})' for k, w in ret.items()) or '—'} | {f(r.ks_moy)} | {s(r.log_rapport_activite)} |")
    L += ['', '| Gain moyen sur les 22 paires | VER | GIT | GRA |', '|---|---|---|---|',
          '| AP | ' + ' | '.join(s(t[f'gAP_{x}'].mean()) for x in ('VER', 'GIT', 'GRA')) + ' |',
          '| R@20 | ' + ' | '.join(s(t[f'gR20_{x}'].mean()) for x in ('VER', 'GIT', 'GRA')) + ' |',
          '| paires où le gain d\'AP > 0 | ' + ' | '.join(f"{int((t[f'gAP_{x}'] > 0).sum())}/22" for x in ('VER', 'GIT', 'GRA')) + ' |', '',
          '## Mesures sans labels (Spearman avec le gain d\'AP de chaque source, descriptif)', '',
          '| Mesure | VER | GIT | GRA |', '|---|---|---|---|']
    for x in ('ks_moy', 'ks_max', 'log_rapport_activite'):
        L.append(f'| {x} | ' + ' | '.join(s(res['spearman_decalage'][f'{x}~gAP_{z}']) for z in ('VER', 'GIT', 'GRA')) + ' |')
    (ROOT / 'FAISABILITE_V2.md').write_text('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()

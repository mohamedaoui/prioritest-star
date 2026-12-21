"""Point 4 du retour du 20/12/2026 : test de faisabilité « le décalage des variables Git prévoit-il le gain de Git ? ».

Règles fixées AVANT tout calcul (ce fichier est commité et daté avant la première exécution) :
  * Paires : toutes les paires de versions consécutives A -> B des 8 projets (Ant 4, Camel 3, Xalan 3, Xerces 3, POI 3,
    Synapse 2, Velocity 2, Log4j 2 : 22 paires). Entraînement sur A et toutes les versions antérieures ; prédiction de
    toutes les classes de B. AUCUN réglage : ExtraTrees 500 arbres, min_samples_leaf = 5, class_weight balanced_subsample,
    moyenne de 3 graines (100, 101, 102), identique pour les deux modèles.
  * ET20 = ExtraTrees sur les 20 métriques (log signé) ; ET3 = ExtraTrees sur les trois vues de R0 (S + E + G).
  * Gain = AP(ET3) - AP(ET20), et de même pour R@20 (budget 20 % des LOC, ordre par score).
  * Mesures de décalage, calculées SANS les labels de B, sur les variables Git de taux
    (commits_rate, fix_rate, added_per_loc, deleted_per_loc), classes avec historique Git (matched > 0) :
      (a) AUC d'un classifieur de domaine A contre B (forêt aléatoire 200 arbres, validation croisée 5 plis stratifiée,
          graine 0) — MESURE PRINCIPALE ;
      (b) statistique KS moyenne et maximale des 4 variables ;
      (c) rapport commits/jour B/A (somme des commits de la fenêtre / durée de la fenêtre de la version), en log ;
      plus la part des classes de B qui ont un historique Git.
  * Analyse : Spearman(gain AP, AUC de domaine) sur les 22 paires ; IC 95 % par bootstrap au niveau projet (2 000
    tirages de projets avec remise, toutes leurs paires) ; retrait d'un projet à la fois ; analyse refaite sans Xalan
    et Log4j (pour eux, le gain R@20 est le critère suivi). Les autres mesures sont rapportées à titre descriptif.
  * Règle de décision (« go ») : Spearman <= -0,4 avec un IC qui exclut 0, POI 2.5 -> 3.0 parmi les 5 paires les plus
    décalées (AUC de domaine), et le signe négatif conservé quel que soit le projet retiré. Sinon : arrêt, résultat
    rapporté tel quel.
  * Remarque : ces paires incluent les versions de test des projets (dont POI 3.0, demandée explicitement). Rien n'est
    réglé ici et rien de ce test ne sert à choisir la configuration finale du point 1.

Usage : python faisabilite.py  -> results/faisabilite/{paires.csv, resultats.json, scatter_ap.png, scatter_r20.png}
"""
import json, sys, warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, spearmanr
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'classic_ml'))
warnings.filterwarnings('ignore')
import retour_encadrante as RE  # noqa: E402

OUT = ROOT / 'results' / 'faisabilite'
PROJ = ['ant', 'camel', 'xalan', 'xerces', 'poi', 'synapse', 'velocity', 'log4j']
RATES = RE.RATES
SEEDS = (100, 101, 102)


def et(seed):
    return ExtraTreesClassifier(500, min_samples_leaf=5, class_weight='balanced_subsample', random_state=seed, n_jobs=2)


def metrics(p, y, loc):
    return RE.ap_(p, y), RE.budget(p, y, np.maximum(loc, 1), .2)[0]


def shift(dA, dB):
    a, b = dA[dA.matched > 0], dB[dB.matched > 0]
    X = np.log1p(pd.concat([a[RATES], b[RATES]]).clip(lower=0).to_numpy(float)); z = np.r_[np.zeros(len(a)), np.ones(len(b))]
    pr = cross_val_predict(RandomForestClassifier(200, min_samples_leaf=5, random_state=0, n_jobs=2), X, z,
                           cv=StratifiedKFold(5, shuffle=True, random_state=0), method='predict_proba')[:, 1]
    ks = [ks_2samp(a[c], b[c]).statistic for c in RATES]
    rate = lambda d: d.commits_w.sum() / max(d.window_days.iloc[0], 1)
    return {'auc_domaine': roc_auc_score(z, pr), 'ks_moy': float(np.mean(ks)), 'ks_max': float(np.max(ks)),
            'log_ratio_commits_jour': float(np.log(max(rate(dB), 1e-9) / max(rate(dA), 1e-9))),
            'part_B_git': float((dB.matched > 0).mean())}


def pairs():
    rows = []
    for p in PROJ:
        d = RE.table(p); r, cols = RE.represent(d, 'R0'); V = RE.VERS_OF[p]
        X3 = r[cols['S'] + cols['E'] + cols['G']].to_numpy(float); X20 = r[RE.FEAT].to_numpy(float); y = d.y.to_numpy()
        for i in range(1, len(V)):
            A, B = V[i - 1], V[i]
            tr = d.version.isin(V[:i]).to_numpy(); te = (d.version == B).to_numpy()
            P = {k: np.mean([et(s).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1] for s in SEEDS], 0) for k, X in (('ET3', X3), ('ET20', X20))}
            m3, m20 = metrics(P['ET3'], y[te], d.loc[te, 'loc_raw'].to_numpy()), metrics(P['ET20'], y[te], d.loc[te, 'loc_raw'].to_numpy())
            row = {'projet': p, 'paire': f'{A}->{B}', 'n_B': int(te.sum()), 'taux_bug_B': float(y[te].mean()),
                   'AP_ET3': m3[0], 'AP_ET20': m20[0], 'R20_ET3': m3[1], 'R20_ET20': m20[1],
                   'gain_AP': m3[0] - m20[0], 'gain_R20': m3[1] - m20[1]}
            row.update(shift(d[d.version == A], d[d.version == B])); rows.append(row)
            print(p, A, B, {k: round(v, 3) for k, v in row.items() if isinstance(v, float)}, flush=True)
    return pd.DataFrame(rows)


def analyse(t, gain='gain_AP', x='auc_domaine', n_boot=2000):
    rho = spearmanr(t[x], t[gain]).correlation
    rng = np.random.default_rng(0); projs = t.projet.unique(); bs = []
    for _ in range(n_boot):
        s = pd.concat([t[t.projet == q] for q in rng.choice(projs, len(projs))])
        if s[x].nunique() > 1 and s[gain].nunique() > 1:
            bs.append(spearmanr(s[x], s[gain]).correlation)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    lopo = {q: float(spearmanr(t[t.projet != q][x], t[t.projet != q][gain]).correlation) for q in projs}
    return {'rho': float(rho), 'ic95': [float(lo), float(hi)], 'sans_un_projet': lopo, 'n': int(len(t))}


def scatter(t, gain, path):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.4, 4.4)); cmap = plt.get_cmap('tab10')
    for i, p in enumerate(PROJ):
        s = t[t.projet == p]; ax.scatter(s.auc_domaine, s[gain], color=cmap(i), label=p.capitalize(), s=42)
        for _, r in s.iterrows():
            ax.annotate(r.paire, (r.auc_domaine, r[gain]), fontsize=6, xytext=(3, 3), textcoords='offset points')
    ax.axhline(0, color='grey', lw=.8)
    ax.set_xlabel('AUC du classifieur de domaine A/B (variables Git de taux)')
    ax.set_ylabel({'gain_AP': 'Gain AP (ET3 − ET20)', 'gain_R20': 'Gain R@20 (ET3 − ET20)'}[gain])
    ax.legend(fontsize=7, ncol=2); fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / 'paires.csv'
    t = pd.read_csv(f) if f.exists() else pairs()
    t.to_csv(f, index=False)
    res = {}
    for gain in ('gain_AP', 'gain_R20'):
        res[gain] = {'toutes': analyse(t, gain),
                     'sans_xalan_log4j': analyse(t[~t.projet.isin(['xalan', 'log4j'])], gain)}
        res[gain]['autres_mesures'] = {x: float(spearmanr(t[x], t[gain]).correlation)
                                       for x in ('ks_moy', 'ks_max', 'log_ratio_commits_jour', 'part_B_git')}
    top5 = t.sort_values('auc_domaine', ascending=False).head(5)
    poi_top = bool(((top5.projet == 'poi') & (top5.paire == '2.5->3.0')).any())
    a = res['gain_AP']['toutes']
    go = a['rho'] <= -0.4 and a['ic95'][1] < 0 and poi_top and all(v < 0 for v in a['sans_un_projet'].values())
    res['regle'] = {'rho<=-0.4': a['rho'] <= -0.4, 'ic_exclut_0': a['ic95'][1] < 0, 'poi_2.5->3.0_top5': poi_top,
                    'signe_robuste': all(v < 0 for v in a['sans_un_projet'].values()), 'go': bool(go),
                    'top5_decales': [f'{r.projet} {r.paire}' for r in top5.itertuples()]}
    json.dump(res, open(OUT / 'resultats.json', 'w'), indent=1)
    scatter(t, 'gain_AP', OUT / 'scatter_ap.png'); scatter(t, 'gain_R20', OUT / 'scatter_r20.png')
    print(json.dumps(res, indent=1))


if __name__ == '__main__':
    main()

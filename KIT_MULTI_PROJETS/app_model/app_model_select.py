"""PRIORITEST-STAR — choix du modèle de l'application (20 métriques CK), optimisé pour l'accuracy, SANS regarder le test.

Règles fixées avant tout calcul :
  * Données : Apache Ant (PROMISE), 20 métriques ; label = au moins un bug. Seules les 20 métriques sont utilisables par
    l'application (elle ne reçoit que du code Java collé : pas d'historique Git).
  * Choix (modèle, réglage, seuil) sur deux plis temporels, chacun dédoublonné comme le script d'origine :
        1.3–1.4 -> 1.5   et   1.3–1.5 -> 1.6
    critère = accuracy moyenne des deux plis, au seuil commun qui la maximise (grille 0,05 … 0,95).
    En cas d'égalité à 0,001 près, le modèle le plus simple (ordre de la liste) l'emporte.
  * Puis entraînement sur Ant 1.3–1.6 (dédoublonné) et UNE évaluation sur Ant 1.7 (dédoublonné) : accuracy, AUC, F1.
    Ant 1.7 a déjà servi auparavant dans le projet : ce chiffre est indicatif, pas une confirmation indépendante.
Usage : python app_model_select.py --data <dossier contenant ant-1.3.csv … ant-1.7.csv>
"""
import argparse, itertools, json, time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

FEATURES = ['wmc', 'dit', 'noc', 'cbo', 'rfc', 'lcom', 'ca', 'ce', 'npm', 'lcom3', 'loc', 'dam', 'moa', 'mfa', 'cam',
            'ic', 'cbm', 'amc', 'max_cc', 'avg_cc']
FOLDS = [(['1.3', '1.4'], '1.5'), (['1.3', '1.4', '1.5'], '1.6')]
TRAIN, TEST = ['1.3', '1.4', '1.5', '1.6'], '1.7'
THR = np.round(np.arange(0.05, 0.951, 0.01), 2)
LOG = FunctionTransformer(lambda X: np.log1p(np.clip(X, 0, None)))


def candidates():
    for C in (0.001, 0.003, 0.01, 0.03, 0.1, 0.144, 0.3, 1, 3, 10):
        yield 'LR', dict(C=C), lambda p: make_pipeline(LOG, StandardScaler(), LogisticRegression(C=p['C'], max_iter=5000))
    for C in (0.01, 0.1, 1):
        yield 'LR équilibrée', dict(C=C), lambda p: make_pipeline(LOG, StandardScaler(), LogisticRegression(C=p['C'], class_weight='balanced', max_iter=5000))
    for leaf, mf in itertools.product((1, 3, 5, 10), ('sqrt', 0.5)):
        yield 'ExtraTrees', dict(min_samples_leaf=leaf, max_features=mf), lambda p: ExtraTreesClassifier(n_estimators=500, n_jobs=-1, random_state=0, **p)
    for leaf, mf in itertools.product((1, 3, 5, 10), ('sqrt', 0.5)):
        yield 'RandomForest', dict(min_samples_leaf=leaf, max_features=mf), lambda p: RandomForestClassifier(n_estimators=500, n_jobs=-1, random_state=0, **p)
    for lr, depth, l2 in itertools.product((0.03, 0.1), (2, 3, None), (0.0, 1.0)):
        yield 'GradientBoosting', dict(learning_rate=lr, max_depth=depth, l2_regularization=l2), \
            lambda p: HistGradientBoostingClassifier(max_iter=200, random_state=0, **p)


def load(data):
    fr = []
    for v in TRAIN + [TEST]:
        d = pd.read_csv(Path(data) / f'ant-{v}.csv'); d['version'] = v; fr.append(d)
    d = pd.concat(fr, ignore_index=True); d['y'] = (d.bug > 0).astype(int)
    return d


def dedup(d):
    return d.drop_duplicates(FEATURES + ['y']).reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', required=True); ap.add_argument('--out', default='resultats_app_model.json')
    a = ap.parse_args(); t0 = time.time(); d = load(a.data)
    folds = [(dedup(d[d.version.isin(tr)]), dedup(d[d.version == va])) for tr, va in FOLDS]
    rows = []
    for name, p, mk in candidates():
        probs = [mk(p).fit(tr[FEATURES].to_numpy(float), tr.y).predict_proba(va[FEATURES].to_numpy(float))[:, 1] for tr, va in folds]
        acc = {t: float(np.mean([accuracy_score(va.y, pr >= t) for (_, va), pr in zip(folds, probs)])) for t in THR}
        t = max(THR, key=lambda t: acc[t])
        rows.append({'modele': name, 'reglage': p, 'seuil': float(t), 'acc_validation': round(acc[t], 4),
                     'acc_plis': [round(accuracy_score(va.y, pr >= t), 4) for (_, va), pr in zip(folds, probs)],
                     'auc_validation': round(float(np.mean([roc_auc_score(va.y, pr) for (_, va), pr in zip(folds, probs)])), 4)})
        print(f"{name:17s} {str(p):60s} seuil {t:.2f}  acc validation {acc[t]:.4f}", flush=True)
    best_acc = max(r['acc_validation'] for r in rows)
    best = next(r for r in rows if r['acc_validation'] >= best_acc - 0.001)
    print('\nRetenu sur la validation :', best)
    # Une seule évaluation sur Ant 1.7
    tr, te = dedup(d[d.version.isin(TRAIN)]), dedup(d[d.version == TEST])
    mk = next(m for n, p, m in candidates() if n == best['modele'] and p == best['reglage'])
    pr = mk(best['reglage']).fit(tr[FEATURES].to_numpy(float), tr.y).predict_proba(te[FEATURES].to_numpy(float))[:, 1]
    pred = (pr >= best['seuil']).astype(int)
    test = {'n_train': len(tr), 'n_test': len(te), 'accuracy': round(accuracy_score(te.y, pred), 4), 'auc': round(roc_auc_score(te.y, pr), 4),
            'f1_bug': round(f1_score(te.y, pred), 4), 'toujours_sans_bug': round(1 - te.y.mean(), 4)}
    print('Test Ant 1.7 (une seule fois) :', test)
    res = {'regles': __doc__, 'retenu': best, 'test_ant_1.7': test, 'tous_les_candidats': rows,
           'modele_actuel_de_l_application': {'accuracy': 0.811, 'auc': 0.800, 'modele': 'LR, C = 0,144, seuil 0,44'},
           'secondes': round(time.time() - t0)}
    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False)); print('->', a.out)


if __name__ == '__main__':
    main()

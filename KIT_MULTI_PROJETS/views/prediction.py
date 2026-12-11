"""Page « Prédiction des bugs » : modèles classiques (classic_ml/train_classic.py).

Probabilité qu'une classe Java contienne au moins un bug, à partir des modèles sauvegardés.
Prérequis : python classic_ml/train_classic.py ... puis python classic_ml/temporal_threshold.py ...
"""
import json
import sys
import warnings
from pathlib import Path

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st

import ui

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'classic_ml'))           # nécessaire pour recharger les modèles (module components)
from train_classic import FEATURES, load_project, add_history, add_process, cols, score  # noqa: E402
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score, recall_score,  # noqa: E402,F401
                             roc_auc_score)

warnings.filterwarnings('ignore')
T = ui.setup()
RES, DATA, PROJECT = ROOT / 'results', ROOT / 'data_csv', 'ant'

MODELS = [
    ('classic_ml/ant/model_temporal_history_fwd.joblib', 'Historique · XGBoost, entraîné sur 1.3–1.6 (recommandé)', 'temporal'),
    ('classic_ml_process/ant/model_temporal_process_fwd.joblib', 'Historique + Git · XGBoost, entraîné sur 1.3–1.6', 'temporal'),
    ('classic_ml/ant/model_temporal_base_fwd.joblib', '20 métriques · régression logistique, entraînée sur 1.3–1.6', 'temporal'),
    ('classic_ml_process/ant/model_process.joblib', 'Historique + Git · XGBoost, 80 % de toutes les versions', 'random'),
    ('classic_ml/ant/model_history.joblib', 'Historique · XGBoost, 80 % de toutes les versions', 'random'),
    ('classic_ml/ant/model_base.joblib', '20 métriques · régression logistique, 80 % de toutes les versions', 'random'),
]
FEATURE_SET_FR = {'base': '20 métriques CK', 'history': '20 métriques + version précédente',
                  'process': '20 métriques + version précédente + historique Git'}
METRIC_FR = {'wmc': 'Méthodes pondérées (WMC)', 'dit': "Profondeur d'héritage (DIT)", 'noc': "Nombre d'enfants (NOC)",
             'cbo': 'Couplage (CBO)', 'rfc': 'Réponse de la classe (RFC)', 'lcom': 'Manque de cohésion (LCOM)',
             'ca': 'Couplage entrant (Ca)', 'ce': 'Couplage sortant (Ce)', 'npm': 'Méthodes publiques (NPM)',
             'lcom3': 'LCOM3', 'loc': 'Lignes de code (LOC)', 'dam': 'Accès aux données (DAM)',
             'moa': 'Agrégation (MOA)', 'mfa': 'Abstraction fonctionnelle (MFA)', 'cam': 'Cohésion des méthodes (CAM)',
             'ic': "Couplage d'héritage (IC)", 'cbm': 'Couplage entre méthodes (CBM)', 'amc': 'Taille moyenne des méthodes (AMC)',
             'max_cc': 'Complexité cyclomatique max', 'avg_cc': 'Complexité cyclomatique moyenne'}


@st.cache_resource
def load_model(rel):
    return joblib.load(RES / rel)


@st.cache_data
def release_data():
    raw, versions = load_project(DATA, PROJECT)
    raw = add_history(raw)
    if (DATA / 'process' / f'{PROJECT}.csv').exists():
        raw = add_process(raw, DATA, PROJECT)
    return raw, versions


def decision_threshold(m, s):
    """Seuil du modèle ; pour la règle « fraction signalée », on signale le même pourcentage de classes."""
    if m.get('decision_rule') == 'flag_rate':
        k = max(1, int(round(m['flag_rate'] * len(s))))
        return float(np.sort(s)[::-1][k - 1]) - 1e-12
    return float(m['threshold'])


ui.header('Prédiction des bugs · Apache Ant', 'Cette classe a-t-elle un bug ?',
          "Modèles classiques (régression logistique, XGBoost) réglés sur les données PROMISE d'Ant. Une classe est "
          "« signalée » quand sa probabilité de bug dépasse le seuil de décision.")

available = [(f, lab, kind) for f, lab, kind in MODELS if (RES / f).exists()]
if not available:
    ui.callout('Aucun modèle trouvé. Lancez <code>python classic_ml/train_classic.py --project ant</code>, puis '
               '<code>python classic_ml/temporal_threshold.py --run results/classic_ml/ant</code>.', 'bad')
    st.stop()

tab_pred, tab_sim, tab_res = st.tabs(['Prédire une version', 'Tester une classe', 'Résultats des modèles'])

# =============================================================================================== 1. prédire
with tab_pred:
    c1, c2 = st.columns([1.6, 1], gap='large')
    choice = c1.selectbox('Modèle', range(len(available)), format_func=lambda i: available[i][1])
    path, label, kind = available[choice]
    m = load_model(path)
    fs = m['feature_set']
    source = c2.segmented_control('Données', ["Version d'Ant", 'Mon fichier CSV'], default="Version d'Ant") or "Version d'Ant"

    raw, versions = release_data()
    if source == "Version d'Ant":
        ver = st.select_slider('Version', options=versions, value=versions[-1])
        d = raw[raw.version == ver].drop_duplicates('name').reset_index(drop=True)
        if kind == 'temporal' and ver != versions[-1]:
            ui.callout(f'La version {ver} a servi à entraîner ce modèle : les scores sont optimistes. '
                       f'La version <b>{versions[-1]}</b> est la seule évaluation honnête.', 'warn')
        elif kind == 'random':
            ui.callout("Ce modèle a été entraîné sur 80 % des classes de toutes les versions : une partie des classes "
                       "affichées a été vue à l'entraînement, les scores sont optimistes.", 'warn')
    else:
        up = st.file_uploader('CSV avec une colonne name et les 20 métriques (colonne bug facultative)', type='csv')
        if up is None:
            ui.callout(f"Colonnes attendues : <code>name</code>, {', '.join(FEATURES)} (et <code>bug</code> pour "
                       "mesurer la qualité de la prédiction).", 'info')
            st.stop()
        d = pd.read_csv(up)
        missing = [c for c in cols(fs) if c not in d.columns]
        if missing:
            ui.callout(f"Ce modèle ({FEATURE_SET_FR[fs]}) a besoin de colonnes absentes du fichier : "
                       f"{', '.join(missing[:6])}{'…' if len(missing) > 6 else ''}. Choisissez un modèle « 20 métriques » "
                       "pour un CSV PROMISE simple.", 'bad')
            st.stop()
        if 'name' not in d.columns:
            d['name'] = [f'classe_{i}' for i in range(len(d))]
        if 'bug' in d.columns:
            d['y'] = (d['bug'] > 0).astype(int)

    X = d[cols(fs)].values.astype(float)
    s = score(m['estimator'], X)
    thr0 = decision_threshold(m, s)
    thr = st.slider('Seuil de décision : une classe est signalée au-dessus de cette probabilité', 0.0, 1.0,
                    float(np.clip(thr0, 0, 1)), 0.01,
                    help=f'Valeur par défaut : {thr0:.2f}, choisie à l\'entraînement. Plus bas = plus de bugs trouvés, '
                         'mais plus de fausses alertes.')
    pred = (s >= thr).astype(int)
    has_y = 'y' in d.columns

    items = [dict(l='Classes', v=f'{len(d)}'),
             dict(l='Signalées « bug »', v=f'{pred.sum()}', u=f'{100 * pred.mean():.0f} %', tone='warm')]
    if has_y:
        y = d['y'].values
        acc, base = accuracy_score(y, pred), 1 - y.mean()
        auc = roc_auc_score(y, s) if 0 < y.sum() < len(y) else float('nan')
        items += [dict(l='Exactitude (accuracy)', v=f'{100 * acc:.1f} %',
                       s=f'{100 * (acc - base):+.1f} points par rapport à « jamais de bug »'),
                  dict(l='Bugs trouvés', v=f'{int((pred & y).sum())}', u=f'/ {int(y.sum())}', tone='accent',
                       s=f'précision {100 * precision_score(y, pred, zero_division=0):.0f} % des signalées'),
                  dict(l='F1 · AUC', v=f'{f1_score(y, pred, zero_division=0):.2f} · {auc:.2f}',
                       s='F1 de la classe bug · capacité à classer')]
    ui.kpis(items)

    out = pd.DataFrame({'classe': d['name'], 'p': s, 'pred': pred, 'loc': d['loc'].astype(int)})
    if has_y:
        out['y'] = d['y'].values
    out = out.sort_values('p', ascending=False).reset_index(drop=True)

    left, right = st.columns([1.5, 1], gap='large')
    with left:
        ui.section('Classes triées par probabilité de bug', f'{len(out)} classes')
        cl = [('Classe', lambda r: ui.short_name(r['classe']), 'nm'),
              ('Probabilité', lambda r: ui.bar(r['p'], 1.0, '{:.2f}'), ''),
              ('Prédiction', lambda r: ui.chip('bug', 'bug') if r['pred'] else ui.chip('sans bug', 'ok'), '')]
        if has_y:
            cl.append(('Réel', lambda r: ui.chip('bug', 'bug') if r['y'] else ui.chip('sans bug', 'ok'), ''))
        cl.append(('Lignes', lambda r: f"{int(r['loc']):,}".replace(',', ' '), 'num'))
        ui.table(out.head(300), cl, height=470)
        if len(out) > 300:
            st.caption(f'Les 300 premières classes sont affichées ; le fichier téléchargé contient les {len(out)}.')
        st.download_button('Télécharger les prédictions (CSV)',
                           out.rename(columns={'p': 'probabilite_bug', 'pred': 'prediction', 'y': 'reel'})
                           .to_csv(index_label='rang').encode('utf-8'),
                           file_name='predictions.csv', mime='text/csv', icon=':material/download:')
    with right:
        ui.section('Répartition des probabilités')
        h = pd.DataFrame({'probabilité': s, 'classe réelle': np.where(d['y'].values == 1, 'bug', 'sans bug')
                          if has_y else 'toutes'})
        color = (alt.Color('classe réelle:N', scale=alt.Scale(domain=['sans bug', 'bug'], range=[T['accent'], T['warm']]))
                 if has_y else alt.value(T['accent']))
        bars = alt.Chart(h).mark_bar(cornerRadiusTopLeft=2, cornerRadiusTopRight=2, opacity=.9).encode(
            x=alt.X('probabilité:Q', bin=alt.Bin(step=0.05), title='Probabilité de bug prédite', scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('count():Q', stack=True, title='Nombre de classes'), color=color,
            tooltip=[alt.Tooltip('probabilité:Q', bin=alt.Bin(step=0.05), title='Probabilité'),
                     alt.Tooltip('count():Q', title='Classes')] + ([alt.Tooltip('classe réelle:N')] if has_y else []))
        rule = alt.Chart(pd.DataFrame({'seuil': [thr]})).mark_rule(color=T['text'], strokeDash=[4, 3], size=2).encode(
            x='seuil:Q', tooltip=[alt.Tooltip('seuil:Q', format='.2f', title='Seuil')])
        ui.chart(bars + rule, 290)
        if has_y:
            tn, fp, fn, tp = confusion_matrix(d['y'].values, pred, labels=[0, 1]).ravel()
            ui.section('Qui est bien classé ?')
            cm = pd.DataFrame({'r': ['Réellement sans bug', 'Réellement avec bug'], 'a': [tn, fn], 'b': [fp, tp]})
            ui.table(cm, [('', lambda r: r['r'], ''),
                          ('Prédit sans bug', lambda r: f"{r['a']}", 'num'),
                          ('Prédit bug', lambda r: f"{r['b']}", 'num')], height=200, rank=False)
            st.caption(f'{tp} bugs trouvés, {fn} manqués ; {fp} fausses alertes.')

    with st.expander('Détail technique du modèle'):
        st.json({'fichier': f'results/{path}', 'variables': FEATURE_SET_FR[fs], 'modèle': m.get('model'),
                 'gestion du déséquilibre': m.get('strategy'), 'seuil par défaut': round(thr0, 4),
                 'règle de décision': m.get('decision_rule', 'seuil de validation croisée'),
                 'hyperparamètres': m.get('params')})

# =============================================================================================== 2. tester une classe
with tab_sim:
    st.write('')
    ui.callout("Entrez les métriques d'une classe (valeurs de départ : médiane des classes d'Ant). Le modèle "
               "« 20 métriques » est utilisé, car il ne demande pas l'historique de la classe.", 'info')
    base_models = [(f, lab) for f, lab, _ in available if 'base' in f]
    if not base_models:
        ui.callout('Modèle « 20 métriques » introuvable.', 'bad')
    else:
        mb = load_model(base_models[0][0])
        raw, _ = release_data()
        med = raw[FEATURES].median()
        with st.form('sim'):
            cs = st.columns(4); vals = {}
            for i, f in enumerate(FEATURES):
                vals[f] = cs[i % 4].number_input(METRIC_FR[f], min_value=0.0, value=float(round(med[f], 3)),
                                                 step=1.0 if med[f] >= 2 else 0.05, key=f'sim_{f}')
            st.form_submit_button('Prédire', type='primary', icon=':material/play_arrow:')
        Xs = np.array([[vals[f] for f in FEATURES]], dtype=float)
        p = float(score(mb['estimator'], Xs)[0]); t = float(mb['threshold'])
        a, b = st.columns([1, 2.4], gap='large')
        with a:
            ui.kpis([dict(l='Probabilité de bug', v=f'{100 * p:.0f} %', tone='warm' if p >= t else 'accent',
                          s=f'seuil du modèle : {100 * t:.0f} %')])
        with b:
            st.write('')
            if p >= t:
                ui.callout(f"<b>Classe à tester en priorité.</b> Sa probabilité dépasse le seuil du modèle "
                           f"({100 * t:.0f} %). Pour comparaison, {100 * raw['y'].mean():.0f} % des classes d'Ant ont un bug.",
                           'bad')
            else:
                ui.callout(f"<b>Risque faible.</b> Sa probabilité reste sous le seuil du modèle ({100 * t:.0f} %). "
                           f"Pour comparaison, {100 * raw['y'].mean():.0f} % des classes d'Ant ont un bug.", 'good')
            st.caption('Les métriques qui comptent le plus : taille (lignes de code), complexité (WMC, RFC, AMC) et '
                       "profondeur d'héritage. Augmentez « Lignes de code » pour voir la probabilité monter.")

# =============================================================================================== 3. résultats
with tab_res:
    rows = []
    for run in ['classic_ml/ant', 'classic_ml_process/ant']:
        f = RES / run / 'final_metrics.json'
        if not f.exists():
            continue
        rep = json.loads(f.read_text(encoding='utf-8'))
        for fs, r in rep.get('test_random_split', {}).items():
            t = r['test'] if 'test' in r else r
            rows.append({'variables': FEATURE_SET_FR.get(fs, fs), 'évaluation': 'test aléatoire (20 %)',
                         'modèle': '/'.join(rep.get('best', {}).get(fs, {}).get(k, '') for k in ('model', 'strategy')),
                         'accuracy': t['accuracy'], 'F1 bug': t['f1_bug'], 'AUC': t['auc'],
                         'baseline': t['baseline_always_clean']})
        fw = RES / run / 'temporal_forward.json'
        if fw.exists():
            for k, r in json.loads(fw.read_text(encoding='utf-8')).items():
                fs = k.split('/')[-1]; t = r['test']
                rows.append({'variables': FEATURE_SET_FR.get(fs, fs), 'évaluation': 'test temporel 1.3–1.6 → 1.7',
                             'modèle': r['model'], 'accuracy': t['accuracy'], 'F1 bug': t['f1_bug'], 'AUC': t['auc'],
                             'baseline': t['baseline_always_clean']})
    if rows:
        tab = pd.DataFrame(rows)
        ui.section('Évaluations finales', 'chaque test n\'a été utilisé qu\'une seule fois')
        best = tab.groupby('évaluation')['accuracy'].transform('max')
        tab['_best'] = tab['accuracy'] == best
        ui.table(tab, [('Variables', lambda r: r['variables'], ''), ('Évaluation', lambda r: r['évaluation'], ''),
                       ('Modèle', lambda r: r['modèle'], ''),
                       ('Accuracy', lambda r: f"{r['accuracy']:.1%}".replace('.', ','), 'num'),
                       ('F1 bug', lambda r: f"{r['F1 bug']:.3f}".replace('.', ','), 'num'),
                       ('AUC', lambda r: f"{r['AUC']:.3f}".replace('.', ','), 'num'),
                       ('« Jamais de bug »', lambda r: f"{r['baseline']:.1%}".replace('.', ','), 'num')],
                 height=320, rank=False, best_row=lambda r: r['_best'])
        st.caption('En gras : meilleure accuracy de chaque évaluation.')
        ch = alt.Chart(tab).mark_point(filled=True, size=170, opacity=1).encode(
            y=alt.Y('variables:N', title=None, sort=list(FEATURE_SET_FR.values()), axis=alt.Axis(labelLimit=330)),
            x=alt.X('accuracy:Q', title='Accuracy sur le test', scale=alt.Scale(domain=[0.7, 0.9])),
            color=alt.Color('évaluation:N', scale=alt.Scale(domain=['test aléatoire (20 %)', 'test temporel 1.3–1.6 → 1.7'],
                                                            range=[T['accent'], T['warm']]), legend=None),
            shape=alt.Shape('évaluation:N', scale=alt.Scale(domain=['test aléatoire (20 %)', 'test temporel 1.3–1.6 → 1.7'],
                                                            range=['circle', 'square']), legend=None),
            tooltip=['variables', 'évaluation', 'modèle', alt.Tooltip('accuracy:Q', format='.3f'),
                     alt.Tooltip('F1 bug:Q', format='.3f'), alt.Tooltip('AUC:Q', format='.3f')])
        base_rule = alt.Chart(pd.DataFrame({'b': [0.767]})).mark_rule(color=T['faint'], strokeDash=[4, 3], size=2).encode(
            x='b:Q', tooltip=[alt.Tooltip('b:Q', title='« Toujours sans bug »', format='.3f')])
        goal = alt.Chart(pd.DataFrame({'b': [0.89]})).mark_rule(color=T['text'], strokeDash=[2, 2], size=2).encode(
            x='b:Q', tooltip=[alt.Tooltip('b:Q', title='Objectif', format='.2f')])
        ui.chart(ch + base_rule + goal, 230)
        st.markdown(f'<div class="legend"><span><i style="background:{T["accent"]};height:10px;width:10px;border-radius:5px"></i>test aléatoire (20 %)</span>'
                    f'<span><i style="background:{T["warm"]};height:10px;width:10px"></i>test temporel 1.3–1.6 → 1.7</span>'
                    f'<span><i style="background:{T["faint"]}"></i>« toujours sans bug » (76,7 %)</span>'
                    f'<span><i style="background:{T["text"]}"></i>objectif de 89 %</span></div>', unsafe_allow_html=True)

    trials = [pd.read_csv(RES / r / 'best_per_study.csv') for r in ['classic_ml/ant', 'classic_ml_process/ant']
              if (RES / r / 'best_per_study.csv').exists()]
    if trials:
        b = pd.concat(trials, ignore_index=True)
        b = b[b.model != 'STACK'].sort_values('cv_accuracy', ascending=False).drop_duplicates(['features', 'model'])
        b['variables'] = b['features'].map(FEATURE_SET_FR)
        n_trials = sum(len(pd.read_csv(RES / r / 'trials.csv')) for r in ['classic_ml/ant', 'classic_ml_process/ant']
                       if (RES / r / 'trials.csv').exists())
        ui.section('Meilleure accuracy en validation croisée, par modèle',
                   f'{n_trials} réglages Optuna · tous plafonnent vers 80 % : la limite vient des données')
        piv = b.pivot_table(index='model', columns='variables', values='cv_accuracy')
        vcols = [c for c in FEATURE_SET_FR.values() if c in piv.columns]
        piv = piv[vcols].reset_index()
        ui.table(piv, [('Modèle', lambda r: r['model'], '')] +
                 [(c, (lambda c: lambda r: '—' if pd.isna(r[c]) else ui.bar(r[c], 1.0, '{:.1%}'))(c), '') for c in vcols],
                 height=360, rank=False)

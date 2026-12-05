"""PRIORITEST-STAR — page « Prédiction des bugs » : modèles classiques (classic_ml/train_classic.py).

Prédit, pour chaque classe Java, la probabilité qu'elle contienne un bug (bug > 0), à partir des modèles sauvegardés.
Prérequis : python classic_ml/train_classic.py ... puis python classic_ml/temporal_threshold.py ...
Lancement : streamlit run app.py   (cette page apparaît dans le menu de gauche)
"""
import json, sys, warnings
from pathlib import Path
import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'classic_ml'))           # nécessaire pour recharger les modèles (module components)
from train_classic import FEATURES, load_project, add_history, add_process, cols, score  # noqa: E402
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score, recall_score,  # noqa: E402
                             roc_auc_score)

warnings.filterwarnings('ignore')
BLUE, ORANGE, GRAY = '#257de0', '#f47230', '#9a9a9a'
st.set_page_config(page_title='PRIORITEST-STAR — prédiction des bugs', layout='wide')
RES = ROOT / 'results'
DATA = ROOT / 'data_csv'
PROJECT = 'ant'

# Modèles proposés : (fichier, libellé, versions vues à l'entraînement)
MODELS = [
    ('classic_ml/ant/model_temporal_history_fwd.joblib', 'Historique — XGBoost, entraîné sur 1.3–1.6 (recommandé)', 'temporal'),
    ('classic_ml_process/ant/model_temporal_process_fwd.joblib', 'Historique + git — XGBoost, entraîné sur 1.3–1.6', 'temporal'),
    ('classic_ml/ant/model_temporal_base_fwd.joblib', '20 métriques — régression logistique, entraînée sur 1.3–1.6', 'temporal'),
    ('classic_ml_process/ant/model_process.joblib', 'Historique + git — XGBoost, 80 % de toutes les versions', 'random'),
    ('classic_ml/ant/model_history.joblib', 'Historique — XGBoost, 80 % de toutes les versions', 'random'),
    ('classic_ml/ant/model_base.joblib', '20 métriques — régression logistique, 80 % de toutes les versions', 'random'),
]
FEATURE_SET_FR = {'base': '20 métriques CK', 'history': '20 métriques + version précédente',
                  'process': '20 métriques + version précédente + historique git'}
METRIC_FR = {'wmc': 'Méthodes pondérées (WMC)', 'dit': "Profondeur d'héritage (DIT)", 'noc': "Nombre d'enfants (NOC)",
             'cbo': 'Couplage (CBO)', 'rfc': 'Réponse de la classe (RFC)', 'lcom': 'Manque de cohésion (LCOM)',
             'ca': 'Couplage afférent (Ca)', 'ce': 'Couplage efférent (Ce)', 'npm': 'Méthodes publiques (NPM)',
             'lcom3': 'LCOM3', 'loc': 'Lignes de code (LOC)', 'dam': "Accès aux données (DAM)",
             'moa': 'Agrégation (MOA)', 'mfa': 'Abstraction fonctionnelle (MFA)', 'cam': 'Cohésion des méthodes (CAM)',
             'ic': "Couplage d'héritage (IC)", 'cbm': 'Couplage entre méthodes (CBM)', 'amc': 'Complexité moyenne des méthodes (AMC)',
             'max_cc': 'Complexité cyclomatique max', 'avg_cc': 'Complexité cyclomatique moyenne'}


@st.cache_resource
def load_model(rel):
    m = joblib.load(RES / rel)
    return m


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


st.title('Prédiction des classes contenant un bug')
st.caption("Modèles classiques (régression logistique, XGBoost) réglés par Optuna sur les CSV PROMISE d'Apache Ant. "
           "Label : la classe a au moins un bug signalé après la sortie de la version.")

available = [(f, lab, kind) for f, lab, kind in MODELS if (RES / f).exists()]
if not available:
    st.error('Aucun modèle trouvé. Lancez : python classic_ml/train_classic.py --project ant, puis '
             'python classic_ml/temporal_threshold.py --run results/classic_ml/ant')
    st.stop()

tab_pred, tab_sim, tab_res = st.tabs(['Prédire une version', 'Simuler une classe', "Résultats de l'entraînement"])

# =============================================================================================== 1. prédire
with tab_pred:
    c1, c2 = st.columns([1.6, 1])
    choice = c1.selectbox('Modèle', range(len(available)), format_func=lambda i: available[i][1])
    path, label, kind = available[choice]
    m = load_model(path)
    fs = m['feature_set']
    source = c2.radio('Données', ["Une version d'Ant du kit", 'Importer un CSV (format PROMISE)'], horizontal=False)

    raw, versions = release_data()
    if source.startswith('Une'):
        ver = st.select_slider('Version', options=versions, value=versions[-1])
        d = raw[raw.version == ver].drop_duplicates('name').reset_index(drop=True)
        st.caption('Toutes les classes de la version sont affichées (doublons compris) : les chiffres peuvent différer '
                   "légèrement de ceux du rapport, calculés après retrait des doublons.")
        if kind == 'temporal' and ver != versions[-1]:
            st.warning(f'La version {ver} a servi à entraîner ce modèle : les scores sont optimistes. '
                       f'La version {versions[-1]} est la seule évaluation honnête.')
        elif kind == 'random':
            st.warning("Ce modèle a été entraîné sur 80 % des classes de toutes les versions : une partie des classes "
                       "affichées a été vue à l'entraînement, les scores sont optimistes.")
    else:
        up = st.file_uploader('CSV avec une colonne name et les 20 métriques (colonne bug facultative)', type='csv')
        if up is None:
            st.info(f"Colonnes attendues : name, {', '.join(FEATURES)} (et bug pour l'évaluation).")
            st.stop()
        d = pd.read_csv(up)
        missing = [c for c in cols(fs) if c not in d.columns]
        if missing:
            st.error(f"Ce modèle ({FEATURE_SET_FR[fs]}) a besoin de colonnes absentes du fichier : {', '.join(missing[:6])}"
                     f"{'…' if len(missing) > 6 else ''}. Choisissez un modèle « 20 métriques » pour un CSV PROMISE simple.")
            st.stop()
        if 'name' not in d.columns:
            d['name'] = [f'classe_{i}' for i in range(len(d))]
        if 'bug' in d.columns:
            d['y'] = (d['bug'] > 0).astype(int)

    X = d[cols(fs)].values.astype(float)
    s = score(m['estimator'], X)
    thr0 = decision_threshold(m, s)
    thr = st.slider('Seuil de décision (probabilité à partir de laquelle une classe est signalée)', 0.0, 1.0,
                    float(np.clip(thr0, 0, 1)), 0.01,
                    help=f"Valeur par défaut choisie à l'entraînement ({m.get('decision_rule', 'seuil de validation croisée')}). "
                         'Plus bas = plus de bugs trouvés, mais plus de fausses alertes.')
    pred = (s >= thr).astype(int)
    has_y = 'y' in d.columns

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric('Classes', len(d))
    k2.metric('Signalées « bug »', f'{pred.sum()} ({100 * pred.mean():.0f} %)')
    if has_y:
        y = d['y'].values
        k3.metric('Accuracy', f'{100 * accuracy_score(y, pred):.1f} %',
                  f'{100 * (accuracy_score(y, pred) - (1 - y.mean())):+.1f} pts vs « jamais de bug »')
        k4.metric('Bugs trouvés (rappel)', f'{int((pred & y).sum())} / {int(y.sum())}',
                  f'précision {100 * precision_score(y, pred, zero_division=0):.0f} %', delta_color='off')
        k5.metric('F1 (classe bug) · AUC', f'{f1_score(y, pred, zero_division=0):.2f} · '
                  f'{roc_auc_score(y, s) if 0 < y.sum() < len(y) else float("nan"):.2f}')

    out = pd.DataFrame({'classe': d['name'], 'probabilité_bug': np.round(s, 3),
                        'prédiction': np.where(pred == 1, 'bug', 'sans bug'), 'loc': d['loc'].astype(int)})
    if has_y:
        out['réel'] = np.where(d['y'].values == 1, 'bug', 'sans bug')
    out = out.sort_values('probabilité_bug', ascending=False).reset_index(drop=True)
    out.index += 1

    left, right = st.columns([1.5, 1])
    with left:
        st.subheader('Classes classées par risque')
        st.dataframe(out, height=420, width='stretch',
                     column_config={'probabilité_bug': st.column_config.ProgressColumn(
                         'Probabilité de bug', min_value=0.0, max_value=1.0, format='%.2f')})
        st.download_button('Télécharger les prédictions (CSV)', out.to_csv(index_label='rang').encode('utf-8'),
                           file_name=f'predictions_{label.split(" —")[0].lower()}.csv', mime='text/csv')
    with right:
        st.subheader('Répartition des probabilités')
        h = pd.DataFrame({'probabilité': s, 'classe réelle': np.where(d['y'].values == 1, 'bug', 'sans bug')
                          if has_y else 'toutes'})
        enc_color = alt.Color('classe réelle:N', scale=alt.Scale(domain=['sans bug', 'bug'], range=[BLUE, ORANGE]),
                              legend=alt.Legend(orient='top', title=None)) if has_y else alt.value(BLUE)
        bars = alt.Chart(h).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3, opacity=.85).encode(
            x=alt.X('probabilité:Q', bin=alt.Bin(step=0.05), title='Probabilité de bug prédite', scale=alt.Scale(domain=[0, 1])),
            y=alt.Y('count():Q', stack=None, title='Nombre de classes'), color=enc_color,
            tooltip=[alt.Tooltip('probabilité:Q', bin=alt.Bin(step=0.05), title='Probabilité'),
                     alt.Tooltip('count():Q', title='Classes')] + ([alt.Tooltip('classe réelle:N')] if has_y else []))
        rule = alt.Chart(pd.DataFrame({'seuil': [thr]})).mark_rule(color='#333', strokeDash=[4, 3], size=2).encode(
            x='seuil:Q', tooltip=[alt.Tooltip('seuil:Q', format='.2f', title='Seuil')])
        st.altair_chart((bars + rule).properties(height=300), width='stretch')
        if has_y:
            tn, fp, fn, tp = confusion_matrix(d['y'].values, pred, labels=[0, 1]).ravel()
            st.markdown('**Matrice de confusion**')
            st.table(pd.DataFrame({'prédit sans bug': [tn, fn], 'prédit bug': [fp, tp]},
                                  index=['réel sans bug', 'réel bug']))

    with st.expander('Détail du modèle'):
        st.write({'fichier': f'results/{path}', 'variables': FEATURE_SET_FR[fs], 'modèle': m.get('model'),
                  'gestion du déséquilibre': m.get('strategy'), 'seuil par défaut': round(thr0, 4),
                  'règle de décision': m.get('decision_rule', 'seuil de validation croisée'),
                  'hyperparamètres': m.get('params')})

# =============================================================================================== 2. simuler
with tab_sim:
    st.markdown('Entrez les métriques d\'une classe (valeurs par défaut : médiane des classes d\'Ant). '
                'Le modèle « 20 métriques » est utilisé, car il ne demande pas l\'historique de la classe.')
    base_models = [(f, lab) for f, lab, _ in available if 'base' in f]
    if not base_models:
        st.warning('Modèle « 20 métriques » introuvable.')
    else:
        mb = load_model(base_models[0][0])
        raw, _ = release_data()
        med = raw[FEATURES].median()
        with st.form('sim'):
            cs = st.columns(4); vals = {}
            for i, f in enumerate(FEATURES):
                vals[f] = cs[i % 4].number_input(METRIC_FR[f], min_value=0.0, value=float(round(med[f], 3)),
                                                 step=1.0 if med[f] >= 2 else 0.05, key=f'sim_{f}')
            ok = st.form_submit_button('Prédire')
        Xs = np.array([[vals[f] for f in FEATURES]], dtype=float)
        p = float(score(mb['estimator'], Xs)[0]); t = float(mb['threshold'])
        a, b = st.columns([1, 2])
        a.metric('Probabilité de bug', f'{100 * p:.0f} %')
        (b.error if p >= t else b.success)(
            f"{'⚠ Classe à tester en priorité' if p >= t else '✓ Risque faible'} — seuil du modèle : {100 * t:.0f} %. "
            f'Base de comparaison : {100 * raw["y"].mean():.0f} % des classes d\'Ant ont un bug.')
        st.caption('Les métriques qui comptent le plus pour ce modèle : taille (loc), complexité (wmc, rfc, amc) et '
                   "profondeur d'héritage (dit). Augmentez « Lignes de code » pour voir la probabilité monter.")

# =============================================================================================== 3. résultats
with tab_res:
    rows = []
    for run, name in [('classic_ml/ant', 'base / history'), ('classic_ml_process/ant', 'process')]:
        f = RES / run / 'final_metrics.json'
        if not f.exists():
            continue
        rep = json.loads(f.read_text(encoding='utf-8'))
        for fs, r in rep.get('test_random_split', {}).items():
            t = r['test'] if 'test' in r else r
            rows.append({'variables': FEATURE_SET_FR.get(fs, fs), 'évaluation': 'test aléatoire 20 % (300 classes)',
                         'modèle': '/'.join(rep.get('best', {}).get(fs, {}).get(k, '') for k in ('model', 'strategy')),'accuracy': t['accuracy'], 'F1 bug': t['f1_bug'],
                         'AUC': t['auc'], 'baseline': t['baseline_always_clean']})
        fw = RES / run / 'temporal_forward.json'
        if fw.exists():
            for k, r in json.loads(fw.read_text(encoding='utf-8')).items():
                fs = k.split('/')[-1]; t = r['test']
                rows.append({'variables': FEATURE_SET_FR.get(fs, fs), 'évaluation': 'test temporel 1.3–1.6 → 1.7',
                             'modèle': r['model'], 'accuracy': t['accuracy'], 'F1 bug': t['f1_bug'], 'AUC': t['auc'],
                             'baseline': t['baseline_always_clean']})
    if rows:
        tab = pd.DataFrame(rows)
        st.subheader('Évaluations finales (test utilisé une seule fois)')
        st.dataframe(tab.style.format({c: '{:.3f}' for c in ['accuracy', 'F1 bug', 'AUC', 'baseline']}),
                     width='stretch', hide_index=True)
        ch = alt.Chart(tab).mark_point(filled=True, size=160, opacity=1, stroke='white', strokeWidth=2).encode(
            y=alt.Y('variables:N', title=None, sort=list(FEATURE_SET_FR.values()),
                    axis=alt.Axis(labelLimit=330, labelFontSize=12)),
            x=alt.X('accuracy:Q', title='Accuracy sur le test', scale=alt.Scale(domain=[0.7, 0.9])),
            color=alt.Color('évaluation:N', scale=alt.Scale(range=[BLUE, ORANGE]), legend=alt.Legend(orient='top', title=None, labelLimit=300)),
            shape=alt.Shape('évaluation:N', legend=None),
            tooltip=['variables', 'évaluation', 'modèle', alt.Tooltip('accuracy:Q', format='.3f'),
                     alt.Tooltip('F1 bug:Q', format='.3f'), alt.Tooltip('AUC:Q', format='.3f')])
        base_rule = alt.Chart(pd.DataFrame({'b': [0.767]})).mark_rule(color=GRAY, strokeDash=[4, 3], size=2).encode(
            x='b:Q', tooltip=[alt.Tooltip('b:Q', title='Baseline « jamais de bug »', format='.3f')])
        goal = alt.Chart(pd.DataFrame({'b': [0.89]})).mark_rule(color='#333', strokeDash=[2, 2], size=2).encode(
            x='b:Q', tooltip=[alt.Tooltip('b:Q', title='Objectif', format='.2f')])
        st.altair_chart((ch + base_rule + goal).properties(height=230), width='stretch')
        st.caption('Ligne grise : baseline « toujours sans bug » (76,7 %). Ligne noire : objectif de 89 %.')

    trials = [pd.read_csv(RES / r / 'best_per_study.csv') for r in ['classic_ml/ant', 'classic_ml_process/ant']
              if (RES / r / 'best_per_study.csv').exists()]
    if trials:
        b = pd.concat(trials, ignore_index=True)
        b = b[b.model != 'STACK'].sort_values('cv_accuracy', ascending=False).drop_duplicates(['features', 'model'])
        b['variables'] = b['features'].map(FEATURE_SET_FR)
        st.subheader('Meilleure accuracy en validation croisée (10 plis) par modèle')
        st.caption(f"{sum(len(pd.read_csv(RES / r / 'trials.csv')) for r in ['classic_ml/ant', 'classic_ml_process/ant'] if (RES / r / 'trials.csv').exists())} "
                   'réglages Optuna au total. Tous les modèles plafonnent autour de 80 % : la limite vient des données, pas du modèle.')
        piv = b.pivot_table(index='model', columns='variables', values='cv_accuracy').round(4)
        st.dataframe(piv.style.format('{:.1%}').background_gradient(cmap='Blues', axis=None), width='stretch')

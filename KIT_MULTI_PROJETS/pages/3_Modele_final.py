"""PRIORITEST-STAR — page « Modèle final » : priorisation par le modèle retenu à l'étape 5.

Modèle retenu par la règle de PROTOCOLE_CONFIRMATION.md : la fusion adaptative à trois vues (statique, évolutive =
variations + Git, relationnelle = descripteurs du graphe d'imports), avec un avantage NON significatif sur ExtraTrees
avec les mêmes vues (+0,012 d'AP en moyenne, p = 0,17). Les deux sont proposés, avec la régression logistique.
Sources : results/adaptive_fusion/<ant|camel>_test_scores.npz et results/confirmation/<projet>.npz.
Lancement : streamlit run app.py   (cette page apparaît dans le menu de gauche)
"""
import json
from pathlib import Path
import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
BLUE, ORANGE, GRAY = '#257de0', '#f47230', '#9a9a9a'
st.set_page_config(page_title='PRIORITEST-STAR — modèle final', layout='wide')
DEV = {'ant': '1.7', 'camel': '1.6'}
RESERVED = {'xalan': '2.7', 'xerces': '1.4.4', 'poi': '3.0', 'synapse': '1.2', 'velocity': '1.6', 'log4j': '1.2'}


MODELS = {'Fusion adaptative (retenue)': ('adapt+SupCon+align_pondere', 'Fusion'),
          'ExtraTrees, trois vues': ('ET (mêmes entrées)', 'ET__S+E+G'),
          'Régression logistique, 20 métriques': (None, 'LR__S')}


@st.cache_data
def load(project, model):
    if project in DEV:
        z = np.load(ROOT / 'results' / 'adaptive_fusion' / f'{project}_test_scores.npz', allow_pickle=True)
        k = MODELS[model][0]; ref = None
        ref_csv = ROOT / 'data_csv' / project / f'{project}-{DEV[project]}.csv'
    else:
        z = np.load(ROOT / 'results' / 'confirmation' / f'{project}.npz', allow_pickle=True)
        k = MODELS[model][1]; ref = z['LR__S']
        ref_csv = ROOT / 'data_csv' / project / f'{project}-{RESERVED[project]}.csv'
    if k is None:
        return None
    df = pd.DataFrame({'classe': z['names'], 'defectueuse': z['y'].astype(bool), 'loc': z['loc'].astype(int),
                       'nouvelle': z['new'].astype(bool), 'score': z[k]})
    if ref is not None and k != 'LR__S':
        df['score_reference'] = ref
    m = pd.read_csv(ref_csv).drop_duplicates('name').set_index('name')[['wmc', 'cbo', 'rfc', 'ca', 'ce', 'max_cc']]
    return df.join(m, on='classe')


st.title('PRIORITEST-STAR — modèle final')
st.caption('Trois vues par classe : métriques statiques ; variations entre versions et historique Git ; descripteurs '
           'du graphe d\'imports. Ant et Camel ont servi au développement ; les six autres projets n\'ont servi à aucun '
           'choix. Sur ces six projets, aucun modèle ne bat de façon fiable la régression logistique (CONFIRMATION.md).')
model = st.radio('Modèle', list(MODELS), horizontal=True)
c1, c2, c3 = st.columns([1.2, 1.2, 1.6])
project = c1.selectbox('Projet', list(DEV) + list(RESERVED),
                       format_func=lambda p: f"{p.capitalize()} {DEV.get(p) or RESERVED[p]}" + ('' if p in DEV else ' (réservé)'))
mode = c2.radio("Ordre d'inspection", ['Densité de risque (risque / LOC)', 'Risque brut'])
pct = c3.slider('Budget (% des LOC totales)', 1, 100, 20)
df = load(project, model)
if df is None:
    st.info('Pas de score de la régression logistique sur les 20 métriques pour ce projet dans les résultats de l\'étape 4.')
    st.stop()
key = df['score'] / np.maximum(df['loc'], 1) if mode.startswith('Densité') else df['score']
d = df.assign(_k=key).sort_values('_k', ascending=False).reset_index(drop=True).drop(columns='_k')
d['loc_cumul_%'] = 100 * d['loc'].cumsum() / d['loc'].sum()
sel = d[d['loc_cumul_%'] <= pct]
tot = int(df['defectueuse'].sum()); found = int(sel['defectueuse'].sum())

m1, m2, m3, m4 = st.columns(4)
m1.metric('Classes à inspecter', f'{len(sel)} / {len(df)}')
m2.metric('Défauts trouvés (rappel)', f'{found} / {tot} ({100 * found / max(1, tot):.0f} %)')
m3.metric('Précision', f'{100 * found / max(1, len(sel)):.0f} %')
m4.metric('Classes défectueuses dans la version', f'{100 * tot / len(df):.0f} %')
if tot / len(df) > 0.7:
    st.warning('Plus de 70 % des classes de cette version sont défectueuses : presque tout ordre trouve des défauts, '
               'les écarts entre modèles y sont peu informatifs.')

left, right = st.columns([1.6, 1])
with left:
    st.subheader('Classes priorisées')
    view = sel[['classe', 'defectueuse', 'nouvelle', 'score', 'loc', 'wmc', 'cbo', 'rfc']].copy()
    view.index = np.arange(1, len(view) + 1); view.index.name = 'rang'
    st.dataframe(view, height=430, width='stretch',
                 column_config={'score': st.column_config.ProgressColumn('score', min_value=0., max_value=1., format='%.3f'),
                                'defectueuse': st.column_config.CheckboxColumn('défaut'),
                                'nouvelle': st.column_config.CheckboxColumn('nouvelle')})
    st.download_button('Télécharger la sélection (CSV)', sel.to_csv(index=False).encode('utf-8'), f'selection_{project}.csv')
with right:
    st.subheader('Résultats de l\'étape 5')
    f = ROOT / 'results' / 'confirmation' / 'summary.json'
    if f.exists() and project in RESERVED:
        s = json.loads(f.read_text())
        rows = [{'modèle': m, 'AP': round(r['AP'], 3), 'R@20 % LOC': round(r['R@20'], 3), 'Popt': round(r['Popt'], 3)}
                for m, r in s['tests'][project].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width='stretch')
    else:
        st.markdown('Ant et Camel : voir `ADAPTIVE_FUSION.md` (étape 4) et `GIT_ABLATION.md` (étape 3b).')

st.subheader('Courbe effort–rappel (tri par densité)')
curves = []
for lab, col in [(model, 'score'), ('Référence (LR, 20 métriques)', 'score_reference')]:
    if col in df:
        s = df.assign(_k=df[col] / np.maximum(df['loc'], 1)).sort_values('_k', ascending=False)
        curves.append(pd.DataFrame({'LOC inspectées (%)': np.r_[0, 100 * s['loc'].cumsum() / s['loc'].sum()],
                                    'Défauts trouvés (%)': np.r_[0, 100 * s['defectueuse'].cumsum() / tot], 'ordre': lab}))
curves.append(pd.DataFrame({'LOC inspectées (%)': [0, 100], 'Défauts trouvés (%)': [0, 100], 'ordre': 'Aléatoire'}))
c = pd.concat(curves)
dom = list(c['ordre'].unique())
chart = alt.Chart(c).mark_line(strokeWidth=2).encode(
    x=alt.X('LOC inspectées (%):Q', scale=alt.Scale(domain=[0, 100])), y=alt.Y('Défauts trouvés (%):Q', scale=alt.Scale(domain=[0, 100])),
    color=alt.Color('ordre:N', scale=alt.Scale(domain=dom, range=[{'Aléatoire': GRAY}.get(o, ORANGE if i == 0 else BLUE) for i, o in enumerate(dom)]),
                    legend=alt.Legend(orient='bottom', title=None)))
rule = alt.Chart(pd.DataFrame({'x': [pct]})).mark_rule(color='#999', strokeDash=[4, 4]).encode(x='x:Q')
st.altair_chart((chart + rule).properties(height=320), width='stretch')

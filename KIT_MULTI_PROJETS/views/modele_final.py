"""Page « Modèle final » : priorisation par les modèles de l'étape 5, sur huit projets.

La règle de PROTOCOLE_CONFIRMATION.md retient la fusion adaptative à trois vues (statique ; évolutive = variations +
Git ; relationnelle = descripteurs du graphe d'imports), avec un avantage NON significatif sur ExtraTrees avec les
mêmes vues (+0,012 d'AP en moyenne, p = 0,17). Les deux sont proposés, avec la régression logistique.
Sources : results/adaptive_fusion/<ant|camel>_test_scores.npz et results/confirmation/<projet>.npz.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import ui

ROOT = Path(__file__).resolve().parent.parent
T = ui.setup()
DEV = {'ant': '1.7', 'camel': '1.6'}
RESERVED = {'xalan': '2.7', 'xerces': '1.4.4', 'poi': '3.0', 'synapse': '1.2', 'velocity': '1.6', 'log4j': '1.2'}
MODELS = {'Fusion adaptative': ('adapt+SupCon+align_pondere', 'Fusion'),
          'ExtraTrees, trois vues': ('ET (mêmes entrées)', 'ET__S+E+G'),
          'Régression logistique': (None, 'LR__S')}
STEP5_NAMES = {'LR / S': 'Rég. logistique · métriques', 'ET / S': 'ExtraTrees · métriques',
               'RF / S': 'Random Forest · métriques', 'ET / S+Git': 'ExtraTrees · métriques + Git',
               'LR / S+E+G': 'Rég. logistique · 3 vues', 'ET / S+E+G': 'ExtraTrees · 3 vues',
               'RF / S+E+G': 'Random Forest · 3 vues', 'Fusion': 'Fusion adaptative · 3 vues'}


@st.cache_data
def load(project, model):
    if project in DEV:
        z = np.load(ROOT / 'results' / 'adaptive_fusion' / f'{project}_test_scores.npz', allow_pickle=True)
        k, ref = MODELS[model][0], None
        ref_csv = ROOT / 'data_csv' / project / f'{project}-{DEV[project]}.csv'
    else:
        z = np.load(ROOT / 'results' / 'confirmation' / f'{project}.npz', allow_pickle=True)
        k, ref = MODELS[model][1], z['LR__S']
        ref_csv = ROOT / 'data_csv' / project / f'{project}-{RESERVED[project]}.csv'
    if k is None:
        return None
    df = pd.DataFrame({'classe': z['names'], 'defectueuse': z['y'].astype(bool), 'loc': z['loc'].astype(int),
                       'nouvelle': z['new'].astype(bool), 'score': z[k]})
    if ref is not None and k != 'LR__S':
        df['score_reference'] = ref
    m = pd.read_csv(ref_csv).drop_duplicates('name').set_index('name')[['wmc', 'cbo', 'rfc', 'ca', 'ce', 'max_cc']]
    return df.join(m, on='classe')


ui.header('Modèle final · étape 5', 'Les modèles retenus, sur huit projets',
          "Chaque classe est décrite par trois vues : ses métriques, son évolution (variations et historique Git) et "
          "sa place dans le graphe des imports. Ant et Camel ont servi au développement ; les six autres projets "
          "n'ont servi à aucun choix.")

c0, c1 = st.columns([1.6, 1], gap='large')
model = c0.segmented_control('Modèle', list(MODELS), default='ExtraTrees, trois vues',
                             help='Fusion adaptative : retenue par la règle du protocole, sans avantage significatif. '
                                  'ExtraTrees sur les trois vues : le modèle enrichi le plus régulier. '
                                  'Régression logistique : la référence, la plus stable entre projets.') or 'ExtraTrees, trois vues'
project = c1.selectbox('Projet', list(DEV) + list(RESERVED),
                       format_func=lambda p: f"{p.capitalize()} {DEV.get(p) or RESERVED[p]}"
                       + (' · développement' if p in DEV else ' · réservé'))
c2, c3 = st.columns([1, 1.6], gap='large')
mode = c2.segmented_control("Ordre d'inspection", ['Risque par ligne', 'Risque brut'], default='Risque par ligne') or 'Risque par ligne'
pct = c3.slider('Budget : part des lignes de code à inspecter (%)', 1, 100, 20)

df = load(project, model)
if df is None:
    ui.callout("Pour Ant et Camel, la régression logistique sur les 20 métriques n'a pas été enregistrée dans les "
               "résultats de l'étape 4 : choisissez un autre modèle ou un projet réservé.", 'info')
    st.stop()
key = df['score'] / np.maximum(df['loc'], 1) if mode == 'Risque par ligne' else df['score']
d = df.assign(_k=key).sort_values('_k', ascending=False).reset_index(drop=True).drop(columns='_k')
d['loc_cumul'] = 100 * d['loc'].cumsum() / d['loc'].sum()
sel = d[d['loc_cumul'] <= pct]
tot, found = int(df['defectueuse'].sum()), int(sel['defectueuse'].sum())
items = [dict(l='Classes à inspecter', v=f'{len(sel)}', u=f'/ {len(df)}'),
         dict(l='Défauts trouvés', v=f'{100 * found / max(1, tot):.0f} %', u=f'{found} / {tot}', tone='warm',
              s='rappel avec ce budget')]
if 'score_reference' in df:
    r = df.assign(_k=df['score_reference'] / np.maximum(df['loc'], 1)).sort_values('_k', ascending=False)
    rf = int(r.loc[(100 * r['loc'].cumsum() / r['loc'].sum()) <= pct, 'defectueuse'].sum())
    diff = 100 * (found - rf) / max(1, tot)
    items.append(dict(l='Par rapport à la régression logistique', v=f'{diff:+.0f} pts', tone='accent',
                      s=f'elle trouve {rf} / {tot} défauts avec le même budget'))
items += [dict(l='Précision', v=f'{100 * found / max(1, len(sel)):.0f} %', s='des classes inspectées sont défectueuses'),
          dict(l='Classes défectueuses', v=f'{100 * tot / len(df):.0f} %', s='dans cette version')]
ui.kpis(items)
if tot / len(df) > 0.7:
    ui.callout('<b>Attention :</b> plus de 70 % des classes de cette version sont défectueuses. Presque tout ordre trouve '
               'des défauts : les écarts entre modèles y disent peu de chose.', 'warn')

left, right = st.columns([1.45, 1], gap='large')
with left:
    ui.section('Classes à inspecter', f'{len(sel)} classes, dans l\'ordre')
    vmax = max(1e-9, d['score'].max())
    ui.table(sel, [('Classe', lambda r: ui.short_name(r['classe']), 'nm'),
                   ('Réel', lambda r: (ui.chip('défaut', 'bug') if r['defectueuse'] else ui.chip('sain', 'ok'))
                    + (' ' + ui.chip('nouvelle', 'new') if r['nouvelle'] else ''), ''),
                   ('Risque', lambda r: ui.bar(r['score'], vmax, '{:.2f}'), ''),
                   ('Lignes', lambda r: f"{int(r['loc']):,}".replace(',', ' '), 'num')], height=470)
    st.caption('« nouvelle » : classe absente de la version précédente, donc sans historique.')
    st.download_button('Télécharger la liste (CSV)', sel.drop(columns='loc_cumul').to_csv(index=False).encode('utf-8'),
                       f'selection_{project}.csv', icon=':material/download:')
with right:
    ui.section('Tous les modèles sur ce projet', 'test unique, 10 graines')
    f = ROOT / 'results' / 'confirmation' / 'summary.json'
    if f.exists() and project in RESERVED:
        s = json.loads(f.read_text())
        rows = pd.DataFrame([{'m': STEP5_NAMES.get(k, k), 'AP': v['AP'], 'R': v['R@20'], 'P': v['Popt']}
                             for k, v in s['tests'][project].items()])
        bestR = rows['R'].max()
        ui.table(rows, [('Modèle', lambda r: r['m'], ''),
                        ('AP', lambda r: f"{r['AP']:.3f}".replace('.', ','), 'num'),
                        ('Rappel 20 %', lambda r: f"{r['R']:.0%}", 'num'),
                        ('Popt', lambda r: f"{r['P']:.3f}".replace('.', ','), 'num')],
                 height=420, rank=False, best_row=lambda r: r['R'] == bestR)
        st.caption('AP : qualité du classement (1 = parfait). Rappel 20 % : part des défauts trouvés en lisant 20 % '
                   'du code, trié par risque par ligne. Popt : aire sous la courbe effort–rappel. En gras : meilleur rappel.')
    else:
        ui.callout('Pour Ant et Camel, les comparaisons détaillées sont dans <code>ADAPTIVE_FUSION.md</code> '
                   '(étape 4) et <code>GIT_ABLATION.md</code> (étape 3b).', 'info')

ui.section('Défauts trouvés selon la part du code lue', 'tri par risque par ligne · survolez pour lire les valeurs')
curves = [(model, df.assign(_k=df['score'] / np.maximum(df['loc'], 1)).sort_values('_k', ascending=False), 'warm')]
if 'score_reference' in df:
    curves.append(('Régression logistique (référence)',
                   df.assign(_k=df['score_reference'] / np.maximum(df['loc'], 1)).sort_values('_k', ascending=False), 'accent'))
ui.effort_chart(curves, pct)

"""Page « Priorisation » : liste des classes d'Ant 1.7 à inspecter sous un budget, modèle STAR-R.

Prérequis : python train_final.py --project ant   puis   python analyse_star.py --project ant
"""
import json
from pathlib import Path

import pandas as pd
import streamlit as st

import ui

ROOT = Path(__file__).resolve().parent.parent
T = ui.setup()


@st.cache_data
def load():
    d = ROOT / 'results' / 'analysis'
    return pd.read_csv(d / 'ranked_classes.csv'), json.loads((d / 'analysis.json').read_text(encoding='utf-8'))


try:
    df, info = load()
except FileNotFoundError:
    ui.callout("Résultats introuvables. Lancez d'abord <code>python train_final.py --project ant</code> puis "
               "<code>python analyse_star.py --project ant</code>.", 'bad')
    st.stop()

ui.header(f"Priorisation · {info['project'].capitalize()} {info['test']}",
          'Quelles classes inspecter, dans quel ordre ?',
          f"{info['n']} classes, dont {info['positives']} défectueuses. Modèle STAR-R "
          f"({' + '.join(info['blend'])}). Réglez le budget : la liste et les indicateurs se mettent à jour.")

# ---------------------------------------------------------------- réglages
c1, c2, c3 = st.columns([1.1, 1.1, 1.6], gap='large')
mode = c1.segmented_control("Ordre d'inspection", ['Risque par ligne', 'Risque brut'], default='Risque par ligne',
                            help="« Risque par ligne » (recommandé) favorise les petites classes risquées : on trouve plus "
                                 "de défauts pour le même nombre de lignes lues.") or 'Risque par ligne'
budget_type = c2.segmented_control('Budget exprimé en', ['% du code', 'Nombre de classes'], default='% du code') or '% du code'
if budget_type == '% du code':
    pct = c3.slider('Budget : part des lignes de code à inspecter (%)', 1, 100, 20)
else:
    k_top = c3.slider('Budget : nombre de classes à inspecter', 1, len(df), 30)
show_labels = st.toggle('Montrer les vrais défauts (mode évaluation)', value=True,
                        help='Désactivez pour voir la liste telle qu\'un testeur la recevrait, sans la réponse.')

key = 'rang_densite' if mode == 'Risque par ligne' else 'rang_risque'
d = df.sort_values(key).reset_index(drop=True)
d['loc_cumul'] = 100 * d['loc'].cumsum() / d['loc'].sum()
sel = d[d['loc_cumul'] <= pct] if budget_type == '% du code' else d.head(k_top)
found, tot = int(sel['defectueuse'].sum()), int(df['defectueuse'].sum())
loc_pct = 100 * sel['loc'].sum() / df['loc'].sum()

items = [dict(l='Classes à inspecter', v=f'{len(sel)}', u=f'/ {len(df)}', s='en haut de la liste'),
         dict(l='Code à lire', v=f'{loc_pct:.0f} %', u=f"{int(sel['loc'].sum()):,} lignes".replace(',', ' '),
              s='des lignes de code de la version')]
if show_labels:
    items += [dict(l='Défauts trouvés', v=f'{100 * found / max(1, tot):.0f} %', u=f'{found} / {tot}', tone='warm',
                   s='rappel : part de tous les défauts de la version'),
              dict(l='Précision', v=f'{100 * found / max(1, len(sel)):.0f} %', tone='accent',
                   s='des classes inspectées ont vraiment un défaut')]
ui.kpis(items)

# ---------------------------------------------------------------- liste + détail
left, right = st.columns([1.7, 1], gap='large')
with left:
    ui.section('Classes à inspecter', f'{len(sel)} classes, dans l\'ordre')
    vmax = max(1e-9, d['score'].max())
    cols = [('Classe', lambda r: ui.short_name(r['classe']), 'nm')]
    if show_labels:
        cols.append(('Réel', lambda r: ui.chip('défaut', 'bug') if r['defectueuse'] else ui.chip('sain', 'ok'), ''))
    cols += [('Risque', lambda r: ui.bar(r['score'], vmax, '{:.2f}'), ''),
             ('Lignes', lambda r: f"{int(r['loc']):,}".replace(',', ' '), 'num'),
             ('Méthodes', lambda r: f"{int(r['wmc'])}", 'num'),
             ('Couplage', lambda r: f"{int(r['cbo'])}", 'num')]
    ui.table(sel, cols, height=470)
    if mode == 'Risque par ligne' and (sel['loc'] == 0).any():
        st.caption('Les classes de 0 ligne (interfaces, classes vides) passent en tête : les inspecter ne coûte rien.')
    st.download_button('Télécharger la liste (CSV)', sel.drop(columns='loc_cumul').to_csv(index=False).encode('utf-8'),
                       'classes_a_inspecter.csv', icon=':material/download:')
with right:
    ui.section('Détail d\'une classe')
    name = st.selectbox('Classe', sel['classe'] if len(sel) else d['classe'],
                        format_func=lambda s: s.replace('org.apache.tools.ant.', ''))
    r = d[d['classe'] == name].iloc[0]
    rank = int(d.index[d['classe'] == name][0]) + 1
    ui.kpis([dict(l='Rang', v=f'{rank}', u=f'/ {len(d)}'), dict(l='Risque', v=f"{r['score']:.2f}", tone='warm')])
    verdict = ''
    if show_labels:
        verdict = ('<b>Réel :</b> ' + (ui.chip('défectueuse', 'bug') if r['defectueuse'] else ui.chip('saine', 'ok')) + '<br>')
    ui.callout(verdict + f"<b>Poids des deux vues :</b> historique {r['alpha_temporel']:.0%}, graphe d'imports "
               f"{1 - r['alpha_temporel']:.0%} · accord entre vues {r['accord_cos']:.2f}".replace('.', ','), 'info')
    names = {'loc': 'Lignes de code', 'wmc': 'Méthodes (WMC)', 'cbo': 'Couplage (CBO)', 'rfc': 'Réponse (RFC)',
             'ca': 'Couplage entrant', 'ce': 'Couplage sortant', 'lcom': 'Manque de cohésion', 'max_cc': 'Complexité max'}
    med = df[list(names)].median()
    met = pd.DataFrame({'m': list(names), 'v': [r[m] for m in names], 'med': [med[m] for m in names]})
    ui.table(met, [('Métrique', lambda x: names[x['m']], ''),
                   ('Classe', lambda x: f"<b>{x['v']:,.0f}</b>".replace(',', ' ') if x['v'] > x['med'] * 1.5
                    else f"{x['v']:,.0f}".replace(',', ' '), 'num'),
                   ('Médiane', lambda x: f"{x['med']:,.0f}".replace(',', ' '), 'num')], height=360, rank=False)
    st.caption('En gras : valeur plus de 1,5 fois supérieure à la médiane du projet.')

# ---------------------------------------------------------------- courbe
if show_labels:
    ui.section('Défauts trouvés selon la part du code lue', 'survolez la courbe pour lire les valeurs')
    budget = pct if budget_type == '% du code' else float(loc_pct)
    ui.effort_chart([('Risque par ligne', df.sort_values('rang_densite'), 'warm'),
                     ('Risque brut', df.sort_values('rang_risque'), 'accent')], budget)
    ui.callout("Le risque est lié à la taille : trié par risque brut, on lit d'abord les grosses classes et le budget "
               "s'épuise vite. Trié par risque par ligne, on trouve environ <b>2,5 fois plus de défauts</b> à 20 % du code.",
               'good')

"""Page « Analyser du code » : coller une classe Java (ou déposer un .java) -> risque de bug et explication.

Chaîne : code source -> métriques par l'outil CK (tools/ck/ck.jar, Java requis) -> échelle PROMISE (calibration sur
Ant 1.7, dashboard/assets/ck_calibration.json) -> régression logistique (dashboard/assets/model_performance.json)
-> probabilité de bug et valeurs SHAP (exactes pour un modèle linéaire).
"""
import html
import json
import shutil
import sys
from pathlib import Path

import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st

import ui

KIT = Path(__file__).resolve().parent.parent
DASH = KIT / 'dashboard'
sys.path.insert(0, str(DASH)); sys.path.insert(0, str(KIT / 'classic_ml'))
T = ui.setup()

LABEL = {'wmc': 'Nombre de méthodes', 'dit': "Profondeur d'héritage", 'noc': "Nombre d'enfants",
         'cbo': 'Couplage entre objets', 'rfc': 'Réponse de la classe', 'lcom': 'Manque de cohésion',
         'ca': 'Couplage entrant', 'ce': 'Couplage sortant', 'npm': 'Méthodes publiques',
         'lcom3': 'Cohésion normalisée', 'loc': 'Taille (lignes)', 'dam': 'Encapsulation des attributs',
         'moa': 'Agrégation', 'mfa': 'Héritage fonctionnel', 'cam': 'Cohésion des méthodes',
         'ic': "Couplage d'héritage", 'cbm': 'Couplage entre méthodes', 'amc': 'Taille moyenne des méthodes',
         'max_cc': 'Complexité max', 'avg_cc': 'Complexité moyenne'}
EXAMPLES = {'Petite classe simple (Temperature)': '1_simple_Temperature.java',
            'Classe moyenne (CsvReportWriter)': '2_moyenne_CsvReportWriter.java',
            'Classe très complexe (PipelineScheduler)': '3_complexe_PipelineScheduler.java'}

ui.header('Analyser du code', 'Collez une classe Java : risque-t-elle de contenir un bug ?',
          "Les 20 métriques de la classe sont calculées avec l'outil CK, ramenées sur l'échelle du jeu PROMISE, puis "
          "données à une régression logistique entraînée sur Apache Ant 1.3–1.6 et testée une fois sur 1.7 (le test "
          "temporel, le plus réaliste). Le résultat est expliqué métrique par métrique.")

# ------------------------------------------------------------------------------------------------ prérequis
missing = []
try:
    from ck_bridge import FEATURES, analyse_java, load_calibration  # noqa: E402
except ImportError as e:
    missing.append(f'le paquet Python <code>{e.name}</code> (<code>pip install {e.name}</code>)')
if shutil.which('java') is None:
    missing.append("Java (JRE 11 ou plus récent), utilisé par l'outil CK pour lire le code")
if not (KIT / 'tools' / 'ck' / 'ck.jar').exists():
    missing.append("l'outil CK (<code>tools/ck/ck.jar</code>)")
if missing:
    ui.callout('<b>Il manque :</b> ' + ' ; '.join(missing) + '. Les autres pages fonctionnent sans.', 'bad')
    st.stop()


@st.cache_resource
def load_everything():
    perf = json.loads((DASH / 'assets' / 'model_performance.json').read_text(encoding='utf-8'))
    return joblib.load(KIT / perf['model_file']), perf, load_calibration()


try:
    MODEL, PERF, CALIB = load_everything()
except FileNotFoundError as e:
    ui.callout(f'Fichier manquant : <code>{html.escape(str(e.filename))}</code>. Lancez '
               '<code>python dashboard/prepare_dashboard.py</code>.', 'bad')
    st.stop()
EST, THR = MODEL['estimator'], float(MODEL['threshold'])
MEAN = PERF['dataset']['mean']


def predict(values):
    x = np.array([[values[f] for f in FEATURES]], dtype=float)
    p = float(EST.predict_proba(x)[0, 1])
    z = EST.named_steps['scale'].transform(EST.named_steps['prepare'].transform(x))[0]
    sv = np.array(PERF['shap_linear']['coef']) * (z - np.array(PERF['shap_linear']['background_mean_z']))
    return p, dict(zip(FEATURES, sv))


def fmt(v):
    if abs(v) >= 100:
        return f'{v:,.0f}'.replace(',', ' ')
    return (f'{v:.2f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}').replace('.', ',')


def decode(raw):
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode('utf-8', errors='replace')


# ------------------------------------------------------------------------------------------------ saisie
left, right = st.columns([1.25, 1], gap='large')
with left:
    ui.section('1. Le code à analyser', 'une classe Java complète')
    c1, c2 = st.columns(2)
    ex = c1.selectbox('Charger un exemple', ['—'] + list(EXAMPLES))
    up = c2.file_uploader('ou déposer un fichier .java', type=['java'])
    if ex != '—' and st.session_state.get('_ex') != ex:
        st.session_state['code'] = (DASH / 'examples' / EXAMPLES[ex]).read_text(encoding='utf-8')
        st.session_state['_ex'] = ex
    if up is not None and st.session_state.get('_up') != up.name + str(up.size):
        st.session_state['_up'] = up.name + str(up.size)
        st.session_state['code'] = decode(up.getvalue())
    code = st.text_area('Code Java', key='code', height=420, label_visibility='collapsed',
                        placeholder='public class MaClasse {\n    // collez ici le code source d\'une classe Java…\n}')
    go = st.button('Analyser le risque', type='primary', icon=':material/play_arrow:', disabled=not (code or '').strip(),
                   width='stretch')
    if go:
        with st.spinner('Calcul des métriques avec CK…'):
            try:
                table, name, _ = analyse_java(code, CALIB, CALIB['medians'])
                st.session_state['an_result'] = (table, name, code)
            except (ValueError, RuntimeError) as e:
                st.session_state.pop('an_result', None)
                ui.callout(f"<b>Analyse impossible.</b> {html.escape(str(e))}", 'bad')

res = st.session_state.get('an_result')
with right:
    ui.section('2. Verdict')
    if not res or res[2] != code:
        ui.callout("Chargez un exemple, collez une classe ou déposez un fichier, puis cliquez sur "
                   "<b>Analyser le risque</b>.", 'info')
        st.stop()
    table, name, _ = res
    values = dict(zip(table['métrique'], table['valeur'].astype(float)))
    status = dict(zip(table['métrique'], table['statut']))
    p, sv = predict(values)
    risky = p >= THR
    tone = 'bad' if risky else 'good'
    col = T['bad'] if risky else T['good']
    st.markdown(f"""<div class="kpi" style="border-top:4px solid {col}">
<div class="l">{html.escape(name)}</div>
<div class="v" style="color:{col};font-size:2.3rem">{'RISQUÉ' if risky else 'PAS RISQUÉ'}</div>
<div class="s">Probabilité de bug estimée à <b>{100 * p:.0f} %</b>. Une classe est signalée au-delà de
{100 * THR:.0f} %.</div>
<div style="position:relative;height:10px;border-radius:5px;background:{T['grid']};margin:26px 0 22px 0">
 <div style="position:absolute;left:0;top:0;bottom:0;width:{100 * p:.1f}%;border-radius:5px;background:{col}"></div>
 <div style="position:absolute;left:{100 * THR:.1f}%;top:-6px;width:2px;height:22px;background:{T['text']}"></div>
 <div style="position:absolute;left:{100 * THR:.1f}%;top:18px;transform:translateX(-50%);font-size:.72rem;color:{T['muted']}">seuil {100 * THR:.0f} %</div>
</div></div>""", unsafe_allow_html=True)

    up_ = [f for f in sorted(FEATURES, key=lambda f: -sv[f]) if sv[f] > 0.05][:2]
    down_ = [f for f in sorted(FEATURES, key=lambda f: sv[f]) if sv[f] < -0.05][:2]
    say = lambda fs: ' et '.join(f'<b>{LABEL[f].lower()}</b> ({fmt(values[f])}, moyenne {fmt(MEAN[f])})' for f in fs)
    parts = ([f"{say(up_)} {'augmentent' if len(up_) > 1 else 'augmente'} le risque"] if up_ else []) + \
            ([f"{say(down_)} {'le réduisent' if len(down_) > 1 else 'le réduit'}"] if down_ else [])
    ui.callout(('Ce qui pèse : ' + ' ; '.join(parts) + '.') if parts else
               'Aucune métrique ne s’écarte nettement de la moyenne des classes d’Ant.', tone)

    ui.section('3. Pourquoi', 'les 5 métriques qui ont le plus pesé')
    top = sorted(FEATURES, key=lambda f: -abs(sv[f]))[:5]
    sh = pd.DataFrame({'métrique': [LABEL[f] for f in top], 'shap': [sv[f] for f in top],
                       'valeur': [values[f] for f in top], 'moyenne': [MEAN[f] for f in top]})
    sh['effet'] = np.where(sh['shap'] > 0, 'augmente le risque', 'diminue le risque')
    lim = max(0.6, float(np.abs(sh['shap']).max()) * 1.2)
    bars = alt.Chart(sh).mark_bar(cornerRadius=3, height=18).encode(
        y=alt.Y('métrique:N', sort=list(sh['métrique']), title=None, axis=alt.Axis(labelLimit=220, labelColor=T['text'])),
        x=alt.X('shap:Q', title='effet sur le risque (← diminue · augmente →)', scale=alt.Scale(domain=[-lim, lim])),
        color=alt.Color('effet:N', scale=alt.Scale(domain=['augmente le risque', 'diminue le risque'],
                                                   range=[T['warm'], T['accent']]), legend=None),
        tooltip=[alt.Tooltip('métrique:N'), alt.Tooltip('valeur:Q', title='cette classe', format='.2f'),
                 alt.Tooltip('moyenne:Q', title="moyenne d'Ant", format='.2f'), alt.Tooltip('shap:Q', title='effet', format='+.2f')])
    zero = alt.Chart(pd.DataFrame({'x': [0]})).mark_rule(color=T['muted']).encode(x='x:Q')
    ui.chart(bars + zero, 200)
    st.markdown(f'<div class="legend"><span><i style="background:{T["warm"]};height:10px"></i>augmente le risque</span>'
                f'<span><i style="background:{T["accent"]};height:10px"></i>diminue le risque</span></div>',
                unsafe_allow_html=True)

ui.section('4. Les 20 métriques de la classe', 'échelle PROMISE, comparée à la moyenne des classes d’Ant')
smax = max(abs(v) for v in sv.values()) or 1
rows = pd.DataFrame({'f': FEATURES})
ui.table(rows, [('Métrique', lambda r: f"{LABEL[r['f']]} <span style='color:{T['faint']};font-size:.75rem'>{r['f']}</span>", ''),
                ('Cette classe', lambda r: f"<b>{fmt(values[r['f']])}</b>", 'num'),
                ('Moyenne Ant', lambda r: fmt(MEAN[r['f']]), 'num'),
                ('Effet', lambda r: f"<div class='bar'><div class='tr' style='max-width:90px'><div class='fl' style='width:"
                 f"{100 * abs(sv[r['f']]) / smax:.0f}%;background:{T['warm'] if sv[r['f']] > 0 else T['accent']}'></div></div>"
                 f"<span class='vl'>{sv[r['f']]:+.2f}</span></div>".replace('.', ','), ''),
                ('Statut', lambda r: ui.chip(status[r['f']], 'new' if status[r['f']] in ('estimée', 'partielle') else 'ok'), '')],
         height=560, rank=False)
est = [f for f in FEATURES if status[f] == 'estimée']
if est:
    ui.callout(f"<b>À savoir.</b> Une classe seule ne dit pas qui l'utilise ni ce qu'elle hérite de sa classe parente : "
               f"{', '.join(LABEL[f].lower() for f in est)} prennent la valeur médiane d'Ant 1.3–1.6 (« estimée »). Conversion CK ajustée sur Ant 1.6 ; sur Ant 1.7, "
               f"ces approximations changent à peine le modèle (AUC "
               f"{CALIB['end_to_end']['ck_metrics']['auc']:.3f} avec CK contre "
               f"{CALIB['end_to_end']['promise_metrics']['auc']:.3f} avec les vraies valeurs).".replace('0.', '0,'), 'info')

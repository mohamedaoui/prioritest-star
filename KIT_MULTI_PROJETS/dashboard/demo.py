"""PRIORITEST — dashboard de démonstration : une classe Java est-elle risquée ?

Gauche (70 %) : analyse d'une classe Java (code collé, fichier .java ou CSV PROMISE -> métriques CK -> colonnes
PROMISE -> modèle). Droite (30 %) : fiche du modèle, mesurée sur le jeu de test verrouillé (chiffres pré-calculés,
rien n'est ré-entraîné). Interrupteur « Mode sombre » en haut à droite (mémorisé dans l'URL : ?theme=dark).

Prérequis (une seule fois) :
    python dashboard/calibrate_ck.py --repo <clone de github.com/apache/ant>
    python dashboard/prepare_dashboard.py
Lancement (depuis KIT_MULTI_PROJETS) :
    streamlit run dashboard/demo.py
"""
import html, io, json, sys, warnings
from pathlib import Path
import altair as alt
import joblib
import numpy as np
import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent; KIT = HERE.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(KIT / 'classic_ml'))   # components : rechargement du modèle
from ck_bridge import FEATURES, analyse_java, load_calibration  # noqa: E402

warnings.filterwarnings('ignore')
st.set_page_config(page_title='PRIORITEST — risque de bug', layout='wide', initial_sidebar_state='collapsed')

SANS = '"IBM Plex Sans", -apple-system, "Segoe UI", Roboto, sans-serif'
MONO = '"IBM Plex Mono", ui-monospace, "Cascadia Mono", Consolas, monospace'
# Graphiques : orange = augmente le risque, bleu = diminue (paire validée daltonisme sur les deux surfaces).
# Rouge et vert sont réservés au verdict.
THEMES = {
    'light': dict(name='light', bg='#f6f5f1', surface='#fdfcfa', code='#f1efe9', rule='#e3e0d8', text='#1c1d21',
                  muted='#6a6d75', faint='#a3a5ab', grid='#ecebe6', accent='#2f74d0', warm='#e8692c',
                  accent_soft='#e6eefa', warm_soft='#fbe9df',
                  red='#b42318', red_soft='#fbeae8', green='#17754a', green_soft='#e6f3ec'),
    'dark': dict(name='dark', bg='#111214', surface='#17181b', code='#1c1d21', rule='#2a2b30', text='#e9e7e2',
                 muted='#9b9da4', faint='#66686f', grid='#222327', accent='#4f8ff0', warm='#e2702f',
                 accent_soft='#1c2738', warm_soft='#33231a',
                 red='#f47b70', red_soft='#2c1a19', green='#4cc38a', green_soft='#16261e'),
}
EXAMPLES = {'Petite classe simple — Temperature': '1_simple_Temperature.java',
            'Classe moyenne — CsvReportWriter': '2_moyenne_CsvReportWriter.java',
            'Classe très complexe — PipelineScheduler': '3_complexe_PipelineScheduler.java'}
SOURCES = ['Code Java', 'Saisie manuelle', 'Fichier CSV']
LABEL = {'wmc': 'Nombre de méthodes', 'dit': "Profondeur d'héritage", 'noc': "Nombre d'enfants",
         'cbo': 'Couplage entre objets', 'rfc': 'Réponse de la classe', 'lcom': 'Manque de cohésion',
         'ca': 'Couplage entrant', 'ce': 'Couplage sortant', 'npm': 'Méthodes publiques',
         'lcom3': 'Cohésion normalisée', 'loc': 'Taille (lignes, bytecode)', 'dam': 'Encapsulation des attributs',
         'moa': 'Agrégation', 'mfa': 'Héritage fonctionnel', 'cam': 'Cohésion des méthodes',
         'ic': "Couplage d'héritage", 'cbm': 'Couplage entre méthodes', 'amc': 'Taille moyenne des méthodes',
         'max_cc': 'Complexité cyclomatique max', 'avg_cc': 'Complexité cyclomatique moy.'}


# ------------------------------------------------------------------------------------------------------ thème
def theme_toggle():
    if 'dark' not in st.session_state:
        st.session_state['dark'] = st.query_params.get('theme') == 'dark'
    dark = st.toggle('Mode sombre', key='dark')
    if dark:
        st.query_params['theme'] = 'dark'
    elif 'theme' in st.query_params:
        del st.query_params['theme']
    return THEMES['dark' if dark else 'light']


def inject_css(T):
    st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
:root {{ color-scheme: {T['name']}; }}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {T['bg']} !important;
  color: {T['text']}; font-family: {SANS}; }}
[data-testid="stHeader"] {{ background: transparent !important; height: 0; }}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}
.block-container {{ padding: 1.4rem 2.4rem 3rem 2.4rem !important; max-width: 1520px; }}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3, [data-testid="stWidgetLabel"] p,
[data-testid="stMarkdownContainer"] {{ color: {T['text']}; font-family: {SANS}; }}
[data-testid="stWidgetLabel"] p {{ font-size: .82rem !important; color: {T['muted']} !important; font-weight: 500; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {T['muted']} !important; }}
[data-testid="stToggle"] p {{ font-size: .85rem !important; color: {T['muted']} !important; }}
/* panneaux : filet fin, coins peu arrondis, pas d'ombre */
[class*="st-key-panel"] {{ background: {T['surface']}; border: 1px solid {T['rule']}; border-radius: 6px;
  padding: 22px 26px 22px 26px; }}
/* champs */
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div,
.stApp input {{ background-color: {T['surface']} !important; color: {T['text']} !important;
  border-color: {T['rule']} !important; border-radius: 4px !important; font-family: {SANS} !important; }}
.stApp textarea {{ background-color: {T['code']} !important; color: {T['text']} !important; font-family: {MONO} !important;
  font-size: .8rem !important; line-height: 1.55 !important; }}
[data-baseweb="textarea"] {{ background-color: {T['code']} !important; border-color: {T['rule']} !important; border-radius: 4px !important; }}
.stApp textarea::placeholder, .stApp input::placeholder {{ color: {T['faint']} !important; font-family: {SANS}; }}
[data-baseweb="select"] svg, [data-testid="stNumberInputContainer"] svg {{ fill: {T['muted']} !important; color: {T['muted']} !important; }}
[data-testid="stSelectboxVirtualDropdown"] {{ background: {T['surface']} !important; border: 1px solid {T['rule']} !important;
  border-radius: 4px !important; }}
[data-testid="stSelectboxVirtualDropdown"] [role="option"] {{ color: {T['text']} !important; }}
[data-testid="stSelectboxVirtualDropdown"] [role="option"][data-focused="true"],
[data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover {{ background: {T['code']} !important; }}
[data-testid="stSelectbox"] div {{ background-color: transparent !important; color: {T['text']} !important; }}
[data-testid="stSelectbox"] [data-baseweb="select"] > div {{ background-color: {T['surface']} !important; }}
[data-baseweb="select"] > div:focus-within, [data-baseweb="textarea"]:focus-within, [data-baseweb="input"]:focus-within {{
  border-color: {T['muted']} !important; box-shadow: none !important; }}
.lg {{ display: inline-flex; gap: 16px; font-size: .8rem; color: {T['muted']}; margin: 2px 0 0 0; }}
.lg i {{ display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 6px; vertical-align: -1px; }}
[data-testid="stNumberInputContainer"] button {{ background: {T['code']} !important; border-color: {T['rule']} !important; }}
[data-testid="stFileUploaderDropzone"] {{ background: transparent !important; border: 1px dashed {T['rule']} !important;
  border-radius: 4px !important; padding: 10px 14px !important; }}
[data-testid="stFileUploaderDropzone"] span, [data-testid="stFileUploaderDropzone"] small,
[data-testid="stFileUploaderDropzone"] svg {{ color: {T['muted']} !important; fill: {T['muted']} !important; }}
[data-testid="stFileUploaderFile"], [data-testid="stFileChip"] {{ background: {T['code']} !important;
  border: 1px solid {T['rule']} !important; border-radius: 4px !important; }}
[data-testid="stFileUploaderFile"] *, [data-testid="stFileChip"] * {{ color: {T['text']} !important; background-color: transparent !important; }}
[data-testid="stFileUploaderFile"] svg, [data-testid="stFileChip"] svg {{ fill: {T['muted']} !important; }}
[data-testid^="stBaseButton-secondary"] {{ background: transparent !important; color: {T['text']} !important;
  border: 1px solid {T['rule']} !important; border-radius: 4px !important; }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{ background: {T['text']} !important;
  border: 1px solid {T['text']} !important; border-radius: 4px !important; padding: .45rem 1.5rem !important; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{ color: {T['bg']} !important;
  font-weight: 600 !important; letter-spacing: .01em; }}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{ opacity: .86; }}
[data-testid="stBaseButton-primary"]:disabled {{ opacity: .35; }}
[data-testid="stForm"] {{ border: none !important; padding: 0 !important; }}
/* source : onglets soulignés */
.st-key-source [role="radiogroup"] {{ gap: 26px; border-bottom: 1px solid {T['rule']}; width: 100%; }}
.st-key-source [data-testid="stRadioOption"] {{ padding: 0 0 9px 0; margin: 0 !important; border-bottom: 2px solid transparent;
  margin-bottom: -1px !important; cursor: pointer; }}
.st-key-source [data-testid="stRadioOption"] p {{ color: {T['muted']} !important; font-weight: 500; font-size: .92rem !important; }}
.st-key-source [data-testid="stRadioOption"][data-selected="true"] {{ border-bottom-color: {T['text']}; }}
.st-key-source [data-testid="stRadioOption"][data-selected="true"] p {{ color: {T['text']} !important; }}
.st-key-source [data-testid="stRadioOption"] > div > div:first-child {{ display: none !important; }}
/* en-tête */
.top {{ display: flex; align-items: baseline; gap: 14px; font-family: {MONO}; font-size: .78rem; color: {T['muted']};
  letter-spacing: .04em; }}
.top b {{ color: {T['text']}; font-weight: 600; letter-spacing: .14em; }}
.hdr h1 {{ font-size: 2.05rem; font-weight: 600; margin: 6px 0 0 0; letter-spacing: -.02em; line-height: 1.15; color: {T['text']}; }}
.hdr .sub {{ color: {T['muted']}; font-size: .95rem; margin-top: 6px; max-width: 760px; }}
/* titres de section numérotés */
.sec {{ display: flex; align-items: baseline; gap: 12px; margin: 0 0 14px 0; }}
.sec .n {{ font-family: {MONO}; font-size: .76rem; color: {T['faint']}; }}
.sec .t {{ font-size: 1.02rem; font-weight: 600; color: {T['text']}; }}
.sec .h {{ font-size: .82rem; color: {T['muted']}; margin-left: auto; }}
.rule {{ border-top: 1px solid {T['rule']}; margin: 22px 0 20px 0; }}
/* verdict */
.verdict {{ display: grid; grid-template-columns: 6px 1fr; column-gap: 20px; margin: 0 0 6px 0; }}
.verdict .bar {{ border-radius: 3px; }}
.verdict .v {{ font-size: 2.6rem; font-weight: 700; letter-spacing: -.01em; line-height: 1; }}
.verdict .cls {{ font-family: {MONO}; font-size: .84rem; color: {T['muted']}; margin-top: 8px; word-break: break-all; }}
.verdict .say {{ font-size: .98rem; color: {T['text']}; margin-top: 10px; line-height: 1.5; max-width: 720px; }}
.gauge {{ position: relative; margin: 30px 0 34px 0; height: 8px; border-radius: 4px; background: {T['grid']}; }}
.gauge .fill {{ position: absolute; left: 0; top: 0; bottom: 0; border-radius: 4px; }}
.gauge .thr {{ position: absolute; top: -7px; width: 2px; height: 22px; background: {T['text']}; }}
.gauge .thr span {{ position: absolute; top: 24px; transform: translateX(-50%); font-family: {MONO}; font-size: .72rem;
  color: {T['muted']}; white-space: nowrap; }}
.gauge .mark {{ position: absolute; top: -26px; transform: translateX(-50%); font-family: {MONO}; font-size: .8rem;
  font-weight: 600; white-space: nowrap; }}
.gauge .ends {{ position: absolute; top: 14px; font-family: {MONO}; font-size: .7rem; color: {T['faint']}; }}
.note {{ font-size: .84rem; color: {T['muted']}; border-left: 2px solid {T['rule']}; padding: 2px 0 2px 12px;
  margin: 4px 0 0 0; line-height: 1.55; }}
.note b {{ color: {T['text']}; font-weight: 600; }}
/* tableaux */
table.tbl {{ width: 100%; border-collapse: collapse; font-size: .86rem; color: {T['text']}; }}
table.tbl th {{ background: {T['surface']}; color: {T['muted']}; font-weight: 500; text-align: left; padding: 7px 10px;
  border-bottom: 1px solid {T['text']}; font-size: .76rem; position: sticky; top: 0; }}
table.tbl td {{ padding: 6px 10px; border-bottom: 1px solid {T['grid']}; vertical-align: middle; }}
table.tbl tr:last-child td {{ border-bottom: none; }}
table.tbl .num {{ text-align: right; font-family: {MONO}; font-size: .8rem; }}
table.tbl .key {{ font-family: {MONO}; font-size: .74rem; color: {T['faint']}; }}
table.tbl .src {{ color: {T['muted']}; font-size: .76rem; }}
.scroll {{ max-height: 260px; overflow: auto; border: 1px solid {T['rule']}; border-radius: 4px; }}
.tag {{ font-family: {MONO}; font-size: .7rem; color: {T['muted']}; }}
.tag.est {{ color: {T['text']}; font-style: italic; border-bottom: 1px dashed {T['faint']}; }}
.hb {{ display: inline-block; height: 6px; border-radius: 3px; vertical-align: middle; }}
.foot {{ color: {T['muted']}; font-size: .76rem; margin-top: 8px; line-height: 1.5; }}
.empty {{ color: {T['muted']}; padding: 26px 0 8px 0; font-size: .95rem; line-height: 1.6; }}
.empty b {{ color: {T['text']}; }}
/* fiche du modèle */
.mname {{ font-size: .9rem; color: {T['text']}; font-weight: 500; line-height: 1.45; }}
.mname span {{ display: block; color: {T['muted']}; font-weight: 400; font-size: .8rem; margin-top: 2px; }}
.krow {{ display: grid; grid-template-columns: 1fr auto; align-items: baseline; padding: 9px 0; border-bottom: 1px solid {T['grid']}; }}
.krow:last-child {{ border-bottom: none; }}
.krow .l {{ font-size: .86rem; color: {T['text']}; }}
.krow .l span {{ display: block; font-size: .74rem; color: {T['muted']}; }}
.krow .n {{ font-family: {MONO}; font-size: 1.35rem; font-weight: 500; color: {T['text']}; }}
.cm {{ display: grid; grid-template-columns: auto 1fr 1fr; gap: 4px; font-size: .76rem; color: {T['muted']}; }}
.cm .c {{ padding: 12px 10px; border-radius: 3px; font-family: {MONO}; font-size: 1.15rem; font-weight: 500; color: {T['text']}; }}
.cm .c small {{ display: block; font-family: {SANS}; font-size: .7rem; color: {T['muted']}; font-weight: 400; margin-top: 2px; }}
.cm .rh {{ align-self: center; padding-right: 6px; text-align: right; }}
.cm .ch {{ text-align: left; padding: 0 0 2px 2px; }}
.imp {{ display: grid; grid-template-columns: 1fr 92px; column-gap: 10px; row-gap: 7px; align-items: center; font-size: .8rem; }}
.imp .k {{ color: {T['text']}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.imp .k i {{ font-style: normal; font-family: {MONO}; font-size: .72rem; color: {T['faint']}; margin-left: 4px; }}
.imp .b {{ height: 6px; border-radius: 3px; background: {T['accent']}; }}
</style>""", unsafe_allow_html=True)


def styled(chart, T, height):
    """Couleurs, police et fond du thème courant pour un graphique Altair (st.altair_chart(theme=None))."""
    return (chart.properties(height=height, background='transparent', padding={'left': 4, 'top': 4, 'right': 8, 'bottom': 2})
            .configure(font=SANS)
            .configure_view(stroke=None)
            .configure_axis(labelColor=T['muted'], titleColor=T['muted'], gridColor=T['grid'], domainColor=T['rule'],
                            tickColor=T['rule'], labelFontSize=11.5, titleFontSize=11.5, titleFontWeight='normal')
            .configure_legend(labelColor=T['text'], titleColor=T['muted'], labelFontSize=12, symbolType='square'))


def show(chart, T, height):
    st.altair_chart(styled(chart, T, height), theme=None, width='stretch')


def sec(n, title, hint=''):
    st.markdown(f"<div class='sec'>{f'<span class=n>{n}</span>' if n else ''}<span class='t'>{title}</span>"
                f"<span class='h'>{hint}</span></div>", unsafe_allow_html=True)


# --------------------------------------------------------------------------------- chargé une seule fois (cache)
@st.cache_resource
def load_everything():
    perf = json.loads((HERE / 'assets' / 'model_performance.json').read_text(encoding='utf-8'))
    calib = load_calibration()
    model = joblib.load(KIT / perf['model_file'])
    return model, perf, calib


def decode(raw):
    for enc in ('utf-8-sig', 'cp1252'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode('utf-8', errors='replace')


def read_promise_csv(raw):
    """CSV PROMISE -> DataFrame (séparateur , ou ; détecté ; virgule décimale acceptée ; format d'origine
    'name, version, name.1, wmc…' accepté)."""
    df = pd.read_csv(io.StringIO(decode(raw)), sep=None, engine='python')
    df.columns = [str(c).strip().lower() for c in df.columns]
    if 'name.1' in df.columns:                      # fichier PROMISE d'origine : name = projet, name.1 = classe
        df['name'] = df['name.1']
    for f in FEATURES + ['bug']:
        if f in df.columns and not pd.api.types.is_numeric_dtype(df[f]):
            df[f] = pd.to_numeric(df[f].astype(str).str.replace(',', '.'), errors='coerce')
    return df


# état conservé quand le widget n'est pas affiché
for _k in ('code',):
    if _k in st.session_state:
        st.session_state[_k] = st.session_state[_k]
if 'source' not in st.session_state:
    st.session_state['source'] = SOURCES[0]
if st.session_state.pop('_goto_csv', False):
    st.session_state['source'] = 'Fichier CSV'

hl, hr = st.columns([6, 1], vertical_alignment='top')
with hr:
    T = theme_toggle()
inject_css(T)
try:
    MODEL, PERF, CALIB = load_everything()
except FileNotFoundError as e:
    st.error(f"Fichier manquant ({e.filename}). Lancez d'abord : "
             'python dashboard/calibrate_ck.py --repo <clone Ant> puis python dashboard/prepare_dashboard.py')
    st.stop()
EST, THR = MODEL['estimator'], float(MODEL['threshold'])
MEAN, MEDIAN = PERF['dataset']['mean'], PERF['dataset']['median']
R2 = {f: q.get('r2_after_mapping') for f, q in CALIB['quality'].items()}


def predict(values):
    """values: dict of the 20 metrics -> (probability of bug, SHAP value of each metric in log-odds)."""
    x = np.array([[values[f] for f in FEATURES]], dtype=float)
    p = float(EST.predict_proba(x)[0, 1])
    z = EST.named_steps['scale'].transform(EST.named_steps['prepare'].transform(x))[0]
    sv = np.array(PERF['shap_linear']['coef']) * (z - np.array(PERF['shap_linear']['background_mean_z']))
    return p, dict(zip(FEATURES, sv))


def reliability(f, status):
    if status == 'estimée':
        return '—'
    r = R2.get(f)
    return '—' if r is None or (isinstance(r, float) and np.isnan(r)) else f'{r:.2f}'


def fmt(v):
    return f'{v:,.0f}'.replace(',', ' ') if abs(v) >= 100 else f'{v:.2f}'.rstrip('0').rstrip('.') if v % 1 else f'{v:.0f}'


def explain(sv, values):
    """One plain-language sentence from the two strongest SHAP terms on each side."""
    up = [f for f in sorted(FEATURES, key=lambda f: -sv[f]) if sv[f] > 0.05][:2]
    down = [f for f in sorted(FEATURES, key=lambda f: sv[f]) if sv[f] < -0.05][:2]
    word = lambda fs: ' et '.join(f"<b>{LABEL[f].lower()}</b> ({fmt(values[f])} contre {fmt(MEAN[f])} en moyenne)" for f in fs)
    parts = []
    if up:
        parts.append(f"{word(up)} {'poussent' if len(up) > 1 else 'pousse'} vers le risque")
    if down:
        parts.append(f"{word(down)} {'le réduisent' if len(down) > 1 else 'le réduit'}")
    if not parts:
        return 'Aucune métrique ne s’écarte nettement de la moyenne.'
    s = ' ; '.join(parts) + '.'                              # s commence par '<b>' : majuscule au premier mot
    return s[:3] + s[3].upper() + s[4:]


with hl:
    st.markdown(f"<div class='top'><b>PRIORITEST</b><span>prédiction de défauts · Apache Ant · PROMISE</span></div>"
                f"<div class='hdr'><h1>Cette classe Java risque-t-elle de contenir un bug&nbsp;?</h1>"
                f"<div class='sub'>Collez une classe, déposez un fichier ou choisissez un exemple : ses 20 métriques "
                f"orientées objet sont calculées puis données à une {PERF['model']['name'].split(' (')[0].lower()} "
                f"entraînée sur 1&#8239;197 classes d'Apache Ant.</div></div>", unsafe_allow_html=True)
st.write('')
left, right = st.columns([7, 3], gap='large')

# =================================================================================================== GAUCHE (70 %)
with left:
    with st.container(key='panel_main'):
        sec('01', 'La classe à analyser')
        mode = st.radio('Source', SOURCES, horizontal=True, label_visibility='collapsed', key='source')
        result = None                                      # (table of metrics, class name)

        if mode == 'Code Java':
            c1, c2 = st.columns([1, 1])
            ex = c1.selectbox('Exemple pour la démo', ['—'] + list(EXAMPLES))
            up = c2.file_uploader('ou déposer un fichier .java (ou un CSV PROMISE)', type=['java', 'csv'])
            if ex != '—' and st.session_state.get('_ex') != ex:
                st.session_state['code'] = (HERE / 'examples' / EXAMPLES[ex]).read_text(encoding='utf-8')
                st.session_state['_ex'] = ex
            if up is not None and st.session_state.get('_up') != getattr(up, 'file_id', up.name):
                st.session_state['_up'] = getattr(up, 'file_id', up.name)
                if up.name.lower().endswith('.csv'):     # un CSV déposé ici bascule vers l'onglet CSV
                    st.session_state['csv'] = (up.name, up.getvalue()); st.session_state['_goto_csv'] = True
                    st.rerun()
                st.session_state['code'] = decode(up.getvalue())
                st.session_state.pop('result', None)
            code = st.text_area('Code Java', key='code', height=260, label_visibility='collapsed',
                                placeholder="Collez ici le code source d'une classe Java…")
            if st.button('Analyser', type='primary', disabled=not (code or '').strip()):
                with st.spinner('Calcul des métriques avec CK…'):
                    try:
                        table, name, _ = analyse_java(code, CALIB, CALIB['medians'])
                        st.session_state['result'] = (table, name, code)
                    except (ValueError, RuntimeError) as e:
                        st.session_state.pop('result', None); st.error(str(e))
            r = st.session_state.get('result')
            if r and r[2] == code:                         # résultat affiché seulement pour le code analysé
                result = r[:2]

        elif mode == 'Saisie manuelle':
            with st.form('manual_form', border=False):
                st.caption("Valeurs par défaut : médiane des classes d'Ant (échelle PROMISE / ckjm).")
                cs = st.columns(4); vals = {}
                for i, f in enumerate(FEATURES):
                    vals[f] = cs[i % 4].number_input(f'{LABEL[f]} ({f})', min_value=0.0, value=float(MEDIAN[f]),
                                                     key=f'm_{f}', step=1.0 if MEDIAN[f] >= 2 else 0.05)
                if st.form_submit_button('Analyser', type='primary'):
                    st.session_state['manual_vals'] = vals
            if 'manual_vals' in st.session_state:
                v = st.session_state['manual_vals']
                result = (pd.DataFrame({'métrique': FEATURES, 'valeur': [v[f] for f in FEATURES], 'statut': 'saisie'}),
                          'classe saisie à la main')

        else:
            up = st.file_uploader('CSV PROMISE (colonnes name, wmc, dit … avg_cc ; bug facultatif)', type=['csv'],
                                  key='csv_up')
            if up is not None:
                st.session_state['csv'] = (up.name, up.getvalue())
            if 'csv' in st.session_state:
                fname, raw = st.session_state['csv']
                try:
                    df = read_promise_csv(raw)
                except Exception as e:                     # noqa: BLE001 - montrer l'erreur de lecture
                    df = None; st.error(f'Lecture du CSV impossible : {e}')
                miss = [f for f in FEATURES if df is not None and f not in df.columns]
                if df is not None and miss:
                    st.error(f"Colonnes manquantes dans {fname} : {', '.join(miss)}")
                elif df is not None:
                    df = df.dropna(subset=FEATURES)
                    if 'name' not in df.columns:
                        df['name'] = [f'classe {i + 1}' for i in range(len(df))]
                    df['name'] = df['name'].astype(str)
                    df['p'] = EST.predict_proba(df[FEATURES].values.astype(float))[:, 1]
                    df = df.sort_values('p', ascending=False).reset_index(drop=True)
                    has_bug = 'bug' in df.columns
                    n_risk = int((df.p >= THR).sum())
                    st.markdown(f"<div class='foot' style='margin:0 0 8px 0'><b>{html.escape(fname)}</b> · {len(df)} "
                                f"classes, dont {n_risk} jugées risquées (probabilité ≥ {100 * THR:.0f} %). "
                                "Triées de la plus risquée à la moins risquée.</div>", unsafe_allow_html=True)
                    rows = ''.join(
                        f"<tr><td class='num'>{i + 1}</td><td>{html.escape(r['name'])}</td>"
                        f"<td class='num'>{100 * r['p']:.0f} %</td>"
                        f"<td><span class='hb' style='width:{90 * r['p']:.0f}px;background:"
                        f"{T['red'] if r['p'] >= THR else T['faint']}'></span></td>"
                        f"<td>{'risqué' if r['p'] >= THR else 'pas risqué'}</td>"
                        + (f"<td class='num'>{int(r['bug'])}</td>" if has_bug else '') + '</tr>'
                        for i, r in df.iterrows())
                    bug_th = "<th style='text-align:right'>bugs réels</th>" if has_bug else ''
                    st.markdown(f"<div class='scroll'><table class='tbl'><tr><th>#</th><th>classe</th>"
                                f"<th style='text-align:right'>risque</th><th></th><th>verdict</th>{bug_th}</tr>{rows}"
                                f"</table></div>", unsafe_allow_html=True)
                    st.write('')
                    pick = st.selectbox('Classe à détailler', df['name'].tolist())
                    row = df[df['name'] == pick].iloc[0]
                    result = (pd.DataFrame({'métrique': FEATURES, 'valeur': [float(row[f]) for f in FEATURES],
                                            'statut': 'fichier CSV'}), str(pick))

        # ------------------------------------------------------------------------------------------- résultat
        st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
        if result is None:
            sec('02', 'Verdict')
            st.markdown("<div class='empty'>Rien à juger pour l'instant. Choisissez un exemple, collez une classe Java "
                        "ou déposez un fichier, puis cliquez sur <b>Analyser</b>.</div>", unsafe_allow_html=True)
        else:
            table, name = result
            values = dict(zip(table['métrique'], table['valeur'].astype(float)))
            p, sv = predict(values)
            risky = p >= THR
            col, soft = (T['red'], T['red_soft']) if risky else (T['green'], T['green_soft'])
            sec('02', 'Verdict')
            st.markdown(
                f"<div class='verdict'><div class='bar' style='background:{col}'></div><div>"
                f"<div class='v' style='color:{col}'>{'RISQUÉ' if risky else 'PAS RISQUÉ'}</div>"
                f"<div class='cls'>{html.escape(name)}</div>"
                f"<div class='say'>Probabilité de bug estimée à <b>{100 * p:.0f} %</b> · confiance "
                f"<b>{100 * (p if risky else 1 - p):.0f} %</b>. Le modèle signale une classe au-delà de "
                f"{100 * THR:.0f} %, le seuil qui maximise l'accuracy en validation.</div>"
                f"<div class='gauge'><div class='fill' style='width:{100 * p:.1f}%;background:{col}'></div>"
                f"<div class='mark' style='left:{100 * p:.1f}%;color:{col}'>{100 * p:.0f} %</div>"
                f"<div class='thr' style='left:{100 * THR:.1f}%'><span>seuil {100 * THR:.0f} %</span></div>"
                f"<div class='ends' style='left:0'>0</div><div class='ends' style='right:0'>100 %</div>"
                f"</div></div></div>", unsafe_allow_html=True)

            st_tab = dict(zip(table['métrique'], table['statut']))
            est = [f for f in FEATURES if st_tab[f] == 'estimée']; part = [f for f in FEATURES if st_tab[f] == 'partielle']
            if est or part:
                st.markdown(
                    "<div class='note'><b>À savoir.</b> Une classe seule ne dit pas qui l'utilise ni ce qu'elle hérite "
                    f"de sa classe parente : {', '.join(est) or '—'} prennent la valeur médiane d'Ant"
                    f"{' et ' + ', '.join(part) + ' ne sont que partiellement calculées' if part else ''}. Sur Ant 1.7, "
                    f"ces approximations changent à peine le modèle (AUC {CALIB['end_to_end']['ck_metrics']['auc']:.3f} "
                    f"avec CK contre {CALIB['end_to_end']['promise_metrics']['auc']:.3f} avec les vraies valeurs).</div>",
                    unsafe_allow_html=True)

            # ---- pourquoi : top 5 SHAP
            st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
            sec('03', 'Pourquoi ce verdict', 'les 5 métriques qui ont le plus pesé (valeurs SHAP)')
            st.markdown(f"<div class='say' style='font-size:.95rem;line-height:1.55;margin:-4px 0 6px 0'>"
                        f"{explain(sv, values)}</div>"
                        f"<div class='lg'><span><i style='background:{T['warm']}'></i>augmente le risque</span>"
                        f"<span><i style='background:{T['accent']}'></i>diminue le risque</span>"
                        f"<span>· étiquette : valeur de la classe (moyenne d'Ant)</span></div>", unsafe_allow_html=True)
            top = sorted(FEATURES, key=lambda f: -abs(sv[f]))[:5]
            sh = pd.DataFrame({'métrique': [LABEL[f] for f in top], 'shap': [sv[f] for f in top],
                               'valeur': [values[f] for f in top], 'moyenne': [MEAN[f] for f in top]})
            sh['effet'] = np.where(sh['shap'] > 0, 'augmente le risque', 'diminue le risque')
            sh['étiquette'] = [f'{fmt(v)}  (moy. {fmt(m)})' for v, m in zip(sh['valeur'], sh['moyenne'])]
            lim = max(0.6, float(np.abs(sh['shap']).max()) * 1.6)
            base = alt.Chart(sh).encode(y=alt.Y('métrique:N', sort=list(sh['métrique']), title=None,
                                                scale=alt.Scale(paddingInner=0.5),
                                                axis=alt.Axis(labelLimit=240, labelOverlap=False, ticks=False,
                                                              domain=False, labelPadding=12, labelColor=T['text'],
                                                              labelFontSize=12.5)))
            bars = base.mark_bar(cornerRadius=3).encode(
                x=alt.X('shap:Q', title='contribution au risque (log-odds)', scale=alt.Scale(domain=[-lim, lim]),
                        axis=alt.Axis(tickCount=5, labelFlush=False, grid=False)),
                color=alt.Color('effet:N', scale=alt.Scale(domain=['augmente le risque', 'diminue le risque'],
                                                           range=[T['warm'], T['accent']]),
                                legend=None),
                tooltip=[alt.Tooltip('métrique:N'), alt.Tooltip('valeur:Q', title='valeur de la classe', format='.2f'),
                         alt.Tooltip('moyenne:Q', title='moyenne du dataset', format='.2f'),
                         alt.Tooltip('shap:Q', title='SHAP', format='+.3f')])
            lab = (base.transform_filter('datum.shap > 0').mark_text(align='left', dx=8, color=T['muted'], fontSize=11.5,
                                                                    font=MONO).encode(x='shap:Q', text='étiquette:N')
                   + base.transform_filter('datum.shap <= 0').mark_text(align='right', dx=-8, color=T['muted'],
                                                                        fontSize=11.5, font=MONO)
                   .encode(x='shap:Q', text='étiquette:N'))
            zero = alt.Chart(pd.DataFrame({'x': [0]})).mark_rule(color=T['text'], strokeWidth=1, opacity=.5).encode(x='x:Q')
            show(bars + zero + lab, T, 240)

            # ---- toutes les métriques
            st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
            sec('04', 'Les 20 métriques', 'valeurs sur l’échelle PROMISE')
            has_src = 'origine' in table
            src = dict(zip(table['métrique'], table['origine'])) if has_src else {}
            smax = max(abs(v) for v in sv.values()) or 1
            body = ''
            for f in FEATURES:
                s = st_tab[f]
                bar = (f"<span class='hb' style='width:{40 * abs(sv[f]) / smax:.0f}px;"
                       f"background:{T['warm'] if sv[f] > 0 else T['accent']}'></span>")
                body += (f"<tr><td>{LABEL[f]} <span class='key'>{f}</span></td><td class='num'><b>{fmt(values[f])}</b></td>"
                         f"<td class='num'>{fmt(MEAN[f])}</td>"
                         f"<td class='num'>{sv[f]:+.2f}</td><td>{bar}</td>"
                         f"<td><span class='tag{' est' if s in ('estimée', 'partielle') else ''}'>{s}</span></td>"
                         + (f"<td class='num'>{reliability(f, s)}</td><td class='src'>{html.escape(src[f])}</td>" if has_src else '')
                         + '</tr>')
            head = ('<tr><th>métrique</th><th style="text-align:right">classe</th><th style="text-align:right">moyenne</th>'
                    '<th style="text-align:right">SHAP</th><th></th><th>statut</th>'
                    + ('<th style="text-align:right">R²</th><th>source</th>' if has_src else '') + '</tr>')
            st.markdown(f"<table class='tbl'>{head}{body}</table>", unsafe_allow_html=True)
            if has_src:
                st.markdown("<div class='foot'>R² : accord entre la valeur calculée par CK et la vraie valeur PROMISE, "
                            "mesuré sur les 745 classes d'Ant 1.7 analysées une par une (PROMISE vient de ckjm, qui lit "
                            "le bytecode compilé).</div>", unsafe_allow_html=True)

# =================================================================================================== DROITE (30 %)
with right:
    k, cm = PERF['kpi'], PERF['confusion_matrix']
    with st.container(key='panel_model'):
        sec('', 'Fiche du modèle')
        st.markdown(
            f"<div class='mname'>{PERF['model']['name']}<span>Seuil {THR:.2f} · jeu de test : 20 % stratifié, "
            f"300 classes, évalué une seule fois. Aucun ré-entraînement ici.</span></div>"
            "<div style='margin-top:12px'>"
            f"<div class='krow'><div class='l'>Accuracy<span>toujours « sans bug » : {100 * k['baseline_always_clean']:.1f} %</span></div>"
            f"<div class='n'>{100 * k['accuracy']:.1f} %</div></div>"
            f"<div class='krow'><div class='l'>AUC<span>hasard : 0,50</span></div><div class='n'>{k['auc']:.3f}</div></div>"
            f"<div class='krow'><div class='l'>F1 de la classe bug<span>toujours « sans bug » : 0</span></div>"
            f"<div class='n'>{k['f1_bug']:.2f}</div></div>"
            f"<div class='krow'><div class='l'>Précision<span>classes signalées qui ont un bug</span></div>"
            f"<div class='n'>{100 * k['precision_bug']:.0f} %</div></div>"
            f"<div class='krow'><div class='l'>Rappel<span>bugs retrouvés</span></div>"
            f"<div class='n'>{100 * k['recall_bug']:.0f} %</div></div></div>", unsafe_allow_html=True)

        st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
        sec('', 'Matrice de confusion', '300 classes')
        tot = sum(cm.values())
        cell = lambda n, good, lab: (f"<div class='c' style='background:{T['accent_soft'] if good else T['warm_soft']}'>"
                                     f"{n}<small>{lab}</small></div>")
        st.markdown(
            "<div class='cm'><div></div><div class='ch'>prédit sans bug</div><div class='ch'>prédit bug</div>"
            f"<div class='rh'>sans bug</div>{cell(cm['TN'], True, 'correct')}{cell(cm['FP'], False, 'fausse alerte')}"
            f"<div class='rh'>bug</div>{cell(cm['FN'], False, 'bug manqué')}{cell(cm['TP'], True, 'correct')}</div>"
            f"<div class='foot'>Lignes : réalité. {cm['TN'] + cm['TP']} classes sur {tot} bien classées.</div>",
            unsafe_allow_html=True)

        st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
        sec('', 'Courbe ROC', f"AUC {k['auc']:.3f}")
        roc = pd.DataFrame({'faux positifs': PERF['roc']['fpr'], 'vrais positifs': PERF['roc']['tpr']})
        area = alt.Chart(roc).mark_area(color=T['accent'], opacity=.1, interpolate='step-after').encode(
            x=alt.X('faux positifs:Q', title='taux de faux positifs', scale=alt.Scale(domain=[0, 1]),
                    axis=alt.Axis(tickCount=5, format='.1f', grid=False)),
            y=alt.Y('vrais positifs:Q', title='taux de vrais positifs', scale=alt.Scale(domain=[0, 1]), stack=None,
                    axis=alt.Axis(tickCount=5, format='.1f')))
        curve = alt.Chart(roc).mark_line(color=T['accent'], strokeWidth=2, interpolate='step-after').encode(
            x='faux positifs:Q', y='vrais positifs:Q',
            tooltip=[alt.Tooltip('faux positifs:Q', format='.2f'), alt.Tooltip('vrais positifs:Q', format='.2f')])
        diag = alt.Chart(pd.DataFrame({'faux positifs': [0, 1], 'vrais positifs': [0, 1]})).mark_line(
            color=T['faint'], strokeDash=[3, 4]).encode(x='faux positifs:Q', y='vrais positifs:Q')
        show(diag + area + curve, T, 200)

        st.markdown("<div class='rule'></div>", unsafe_allow_html=True)
        sec('', 'Ce que le modèle regarde', 'top 10, SHAP moyen')
        gi = PERF['global_importance']; gmax = max(g['mean_abs_shap'] for g in gi)
        st.markdown("<div class='imp'>" + ''.join(
            f"<div class='k' title='{g['direction']}'>{LABEL[g['feature']]}<i>{g['feature']}</i></div>"
            f"<div><div class='b' style='width:{100 * g['mean_abs_shap'] / gmax:.0f}%'></div></div>" for g in gi)
            + "</div><div class='foot'>Importance moyenne sur le jeu de test : la taille, le nombre de méthodes et "
              "le couplage dominent.</div>", unsafe_allow_html=True)

"""PRIORITEST-STAR — style commun de l'application (thème clair / sombre, cartes, tableaux, graphiques).

Chaque page appelle `T = ui.setup()` en premier : le thème choisi dans la barre latérale est appliqué (CSS) et
renvoyé sous forme de dictionnaire de couleurs, utilisé ensuite par les graphiques Altair (`ui.chart`).
Le choix du thème est gardé dans l'URL (?theme=dark) pour survivre à un rechargement.
"""
import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

SANS = '"IBM Plex Sans", "Segoe UI", -apple-system, Roboto, sans-serif'
MONO = '"IBM Plex Mono", "Cascadia Mono", Consolas, ui-monospace, monospace'

# Orange = le modèle / « défaut » ; bleu = référence / « sain » ; gris = hasard. Paire lisible par les daltoniens.
THEMES = {
    'light': dict(name='light', bg='#F6F5F1', side='#EEECE6', surface='#FFFFFF', soft='#F1EFEA', rule='#E0DDD5',
                  text='#14213D', muted='#5B6475', faint='#9AA0AB', grid='#ECEAE4',
                  accent='#2F6FB0', accent_soft='#E3ECF7', warm='#C8601F', warm_soft='#FBEBDF',
                  good='#2F6B3A', good_soft='#E5F1E7', bad='#A8322A', bad_soft='#F8E5E3'),
    'dark': dict(name='dark', bg='#0E131B', side='#121925', surface='#161E2B', soft='#1B2433', rule='#283346',
                 text='#E7EBF1', muted='#9BA6B7', faint='#66728A', grid='#202A3A',
                 accent='#6AA5EC', accent_soft='#18273D', warm='#F08A4B', warm_soft='#33231A',
                 good='#5CC08A', good_soft='#16291F', bad='#F07B70', bad_soft='#311B1A'),
}


def theme():
    return THEMES['dark' if st.session_state.get('dark') else 'light']


def theme_toggle():
    """Interrupteur de la barre latérale (appelé une fois, par app.py)."""
    if 'dark' not in st.session_state:
        st.session_state['dark'] = st.query_params.get('theme') == 'dark'
    st.toggle('Mode sombre', key='dark')
    if st.session_state['dark']:
        st.query_params['theme'] = 'dark'
    elif 'theme' in st.query_params:
        del st.query_params['theme']


def setup():
    T = theme()
    inject_css(T)
    return T


def inject_css(T):
    st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');
:root {{ color-scheme: {T['name']}; }}
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {T['bg']} !important;
  color: {T['text']}; font-family: {SANS}; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stToolbar"] [data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{ display: none !important; }}
.block-container {{ padding: 2.2rem 2.6rem 3rem 2.6rem !important; max-width: 1480px; }}
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3,
[data-testid="stMarkdownContainer"] {{ color: {T['text']}; font-family: {SANS}; }}
.stApp code {{ background: {T['soft']}; color: {T['text']}; }}
[data-testid="stWidgetLabel"] p {{ font-size: .82rem !important; color: {T['muted']} !important; font-weight: 500; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {T['muted']} !important; }}
[data-testid="stIconMaterial"], .material-symbols-rounded {{ font-family: "Material Symbols Rounded" !important; }}
/* contrôles segmentés */
button[data-variant="segmented_control"] {{ background: {T['surface']} !important; border-color: {T['rule']} !important; }}
button[data-variant="segmented_control"] p {{ color: {T['muted']} !important; font-weight: 500; }}
button[data-variant="segmented_control"][aria-checked="true"] {{ background: {T['warm_soft']} !important;
  border-color: {T['warm']} !important; z-index: 1; }}
button[data-variant="segmented_control"][aria-checked="true"] p {{ color: {T['warm']} !important; font-weight: 600; }}
[data-testid="stTooltipIcon"] button {{ background: transparent !important; border: none !important; }}
[data-testid="stTooltipIcon"] svg {{ color: {T['faint']} !important; stroke: {T['faint']} !important; }}
/* barre latérale */
[data-testid="stSidebar"] {{ background: {T['side']} !important; border-right: 1px solid {T['rule']}; }}
[data-testid="stSidebar"] * {{ color: {T['text']}; }}
[data-testid="stSidebarNav"] a {{ border-radius: 6px; }}
[data-testid="stSidebarNav"] a span {{ color: {T['muted']} !important; font-weight: 500; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: {T['surface']} !important; border: 1px solid {T['rule']}; }}
[data-testid="stSidebarNav"] a[aria-current="page"] span {{ color: {T['text']} !important; font-weight: 600; }}
[data-testid="stSidebarNav"] a:hover {{ background: {T['soft']} !important; }}
[data-testid="stSidebarNavSeparator"] {{ border-color: {T['rule']} !important; }}
[data-testid="stSidebarHeader"] {{ display: none; }}
.brand {{ font-weight: 700; font-size: 1.05rem; letter-spacing: .02em; color: {T['text']}; margin: 4px 0 0 0; }}
.brand small {{ display: block; font-weight: 400; font-size: .78rem; color: {T['muted']}; letter-spacing: 0; margin-top: 2px; }}
.side-help {{ font-size: .8rem; color: {T['muted']}; line-height: 1.5; border-top: 1px solid {T['rule']}; padding-top: 12px; }}
.side-help b {{ color: {T['text']}; }}
/* champs et boutons */
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="select"] > div, .stApp input {{
  background-color: {T['surface']} !important; color: {T['text']} !important; border-color: {T['rule']} !important;
  border-radius: 6px !important; }}
[data-baseweb="textarea"], .stApp textarea {{ background-color: {T['surface']} !important; color: {T['text']} !important;
  border-color: {T['rule']} !important; border-radius: 6px !important; }}
.stApp textarea {{ font-family: "JetBrains Mono", "Cascadia Code", Consolas, monospace !important; font-size: .82rem !important;
  line-height: 1.5 !important; caret-color: {T['warm']} !important; }}
.stApp textarea::placeholder {{ color: {T['faint']} !important; opacity: 1 !important; }}
[data-testid="stFileUploaderDropzone"] {{ background: {T['surface']} !important; border: 1px dashed {T['rule']} !important; }}
[data-testid="stFileUploaderDropzone"] * {{ color: {T['muted']} !important; }}
[data-baseweb="select"] svg, [data-testid="stNumberInputContainer"] svg {{ fill: {T['muted']} !important; }}
[data-testid="stSelectboxVirtualDropdown"], [data-baseweb="popover"] ul, [data-baseweb="menu"] {{
  background: {T['surface']} !important; border: 1px solid {T['rule']} !important; }}
[data-testid="stSelectboxVirtualDropdown"] [role="option"], [data-baseweb="menu"] li {{ color: {T['text']} !important; }}
[data-testid="stSelectboxVirtualDropdown"] [role="option"]:hover, [role="option"][aria-selected="true"] {{ background: {T['soft']} !important; }}
[data-testid="stSelectbox"] div {{ color: {T['text']} !important; }}
[data-baseweb="select"] > div > div {{ background: transparent !important; }}
[data-testid="stNumberInputContainer"] button {{ background: {T['soft']} !important; border-color: {T['rule']} !important; }}
[data-testid^="stBaseButton-secondary"], [data-testid="stDownloadButton"] button {{ background: {T['surface']} !important;
  color: {T['text']} !important; border: 1px solid {T['rule']} !important; border-radius: 6px !important; }}
[data-testid^="stBaseButton-secondary"]:hover, [data-testid="stDownloadButton"] button:hover {{ border-color: {T['accent']} !important; }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{ background: {T['accent']} !important;
  border: none !important; border-radius: 6px !important; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{ color: #FFFFFF !important; font-weight: 600; }}
[data-testid="stFileUploaderDropzone"] {{ background: {T['surface']} !important; border: 1px dashed {T['rule']} !important; }}
[data-testid="stForm"] {{ border: 1px solid {T['rule']} !important; border-radius: 10px; background: {T['surface']}; }}
[data-testid="stSlider"] [data-testid="stSliderThumbValue"], [data-testid="stSliderTickBarMin"],
[data-testid="stSliderTickBarMax"] {{ color: {T['muted']} !important; }}
/* onglets */
[data-baseweb="tab-list"] {{ gap: 22px; border-bottom: 1px solid {T['rule']}; }}
[data-baseweb="tab"] {{ background: transparent !important; padding: 8px 2px !important; }}
[data-baseweb="tab"] p {{ color: {T['muted']} !important; font-weight: 500; font-size: .95rem !important; }}
[data-baseweb="tab"][aria-selected="true"] p {{ color: {T['text']} !important; font-weight: 600; }}
[data-baseweb="tab-highlight"] {{ background: {T['warm']} !important; }}
[data-baseweb="tab-border"] {{ display: none; }}
[data-testid="stPageLink"] p, [data-testid="stPageLink"] span {{ color: {T['text']} !important; font-weight: 500; }}
[data-testid="stPageLink"] [data-testid="stIconMaterial"] {{ color: {T['warm']} !important; }}
[data-testid="stPageLink"] a:hover {{ background: {T['soft']} !important; }}
[data-testid="stExpander"] details {{ background: {T['surface']}; border: 1px solid {T['rule']} !important; border-radius: 8px; }}
[data-testid="stExpander"] summary p {{ color: {T['text']} !important; font-weight: 500; }}
/* en-tête de page */
.eyebrow {{ font-size: .74rem; letter-spacing: .14em; text-transform: uppercase; color: {T['warm']}; font-weight: 600; }}
.hdr h1 {{ font-size: 2.1rem; font-weight: 700; margin: 4px 0 0 0; letter-spacing: -.02em; line-height: 1.15; color: {T['text']}; }}
.hdr .sub {{ color: {T['muted']}; font-size: 1rem; margin: 8px 0 4px 0; max-width: 900px; line-height: 1.55; }}
/* titres de section */
.sec {{ display: flex; align-items: baseline; gap: 4px 12px; margin: 26px 0 10px 0; flex-wrap: wrap; }}
.sec .t {{ font-size: 1.12rem; font-weight: 600; color: {T['text']}; }}
.sec .h {{ font-size: .84rem; color: {T['muted']}; }}
/* cartes d'indicateurs */
.kpis {{ display: grid; gap: 14px; margin: 18px 0 6px 0; }}
.kpi {{ background: {T['surface']}; border: 1px solid {T['rule']}; border-radius: 10px; padding: 16px 18px; }}
.kpi .l {{ font-size: .78rem; color: {T['muted']}; font-weight: 500; }}
.kpi .v {{ font-size: 1.85rem; font-weight: 600; color: {T['text']}; margin-top: 4px; line-height: 1.1; font-variant-numeric: tabular-nums; }}
.kpi .v small {{ font-size: .95rem; color: {T['muted']}; font-weight: 500; margin-left: 4px; }}
.kpi .s {{ font-size: .8rem; color: {T['muted']}; margin-top: 6px; line-height: 1.4; }}
.kpi.warm {{ border-top: 3px solid {T['warm']}; }}
.kpi.accent {{ border-top: 3px solid {T['accent']}; }}
/* encadrés */
.call {{ border-radius: 8px; padding: 11px 15px; font-size: .9rem; line-height: 1.55; margin: 10px 0; border: 1px solid {T['rule']};
  background: {T['surface']}; color: {T['text']}; }}
.call b {{ color: {T['text']}; }}
.call.info {{ border-left: 4px solid {T['accent']}; }}
.call.warn {{ border-left: 4px solid {T['warm']}; background: {T['warm_soft']}; }}
.call.good {{ border-left: 4px solid {T['good']}; background: {T['good_soft']}; }}
.call.bad {{ border-left: 4px solid {T['bad']}; background: {T['bad_soft']}; }}
/* tableaux */
.tblwrap {{ border: 1px solid {T['rule']}; border-radius: 10px; overflow: auto; background: {T['surface']}; }}
table.tbl {{ width: 100%; border-collapse: collapse; font-size: .86rem; color: {T['text']}; }}
table.tbl, table.tbl th, table.tbl td {{ border-left: none !important; border-right: none !important; border-top: none !important; }}
table.tbl {{ border: none !important; margin: 0 !important; }}
table.tbl th {{ background: {T['surface']}; color: {T['muted']}; font-weight: 600; text-align: left; padding: 9px 10px;
  border-bottom: 1px solid {T['rule']}; font-size: .74rem; text-transform: uppercase; letter-spacing: .05em;
  position: sticky; top: 0; z-index: 1; white-space: nowrap; }}
table.tbl td {{ padding: 7px 10px; border-bottom: 1px solid {T['grid']}; vertical-align: middle; white-space: nowrap; }}
table.tbl tr:last-child td {{ border-bottom: none; }}
table.tbl tr:hover td {{ background: {T['soft']}; }}
table.tbl .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
table.tbl .rk {{ color: {T['faint']}; text-align: right; width: 36px; font-variant-numeric: tabular-nums; }}
table.tbl td.nm {{ font-family: {MONO}; font-size: .8rem; }}
table.tbl .nm .cl {{ color: {T['text']}; font-weight: 500; }}
table.tbl .nm .pk {{ color: {T['faint']}; font-size: .72rem; margin-left: 8px; }}
.nmw {{ max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
table.tbl tr.best td {{ font-weight: 600; }}
.bar {{ display: flex; align-items: center; gap: 8px; min-width: 96px; }}
.bar .tr {{ flex: 1; height: 6px; border-radius: 3px; background: {T['grid']}; overflow: hidden; }}
.bar .fl {{ height: 6px; border-radius: 3px; background: {T['warm']}; }}
.bar .vl {{ font-variant-numeric: tabular-nums; font-size: .8rem; color: {T['muted']}; min-width: 38px; text-align: right; }}
.chip {{ display: inline-block; font-size: .72rem; font-weight: 600; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }}
.chip.bug {{ background: {T['warm_soft']}; color: {T['warm']}; }}
.chip.ok {{ background: {T['soft']}; color: {T['muted']}; }}
.chip.new {{ background: {T['accent_soft']}; color: {T['accent']}; }}
/* cartes de l'accueil */
.cards {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin: 12px 0; }}
.card {{ background: {T['surface']}; border: 1px solid {T['rule']}; border-radius: 12px; padding: 20px 22px; }}
.card .n {{ font-size: .74rem; letter-spacing: .12em; text-transform: uppercase; color: {T['warm']}; font-weight: 600; }}
.card h3 {{ margin: 6px 0 8px 0; font-size: 1.15rem; font-weight: 600; color: {T['text']}; }}
.card p {{ font-size: .9rem; color: {T['muted']} !important; line-height: 1.55; margin: 0; }}
.big {{ font-size: 2.4rem; font-weight: 700; color: {T['warm']}; line-height: 1; margin: 4px 0 8px 0; }}
.big.blue {{ color: {T['accent']}; }}
.legend {{ display: flex; gap: 18px; font-size: .8rem; color: {T['muted']}; margin: 4px 0; flex-wrap: wrap; }}
.legend i {{ display: inline-block; width: 12px; height: 3px; border-radius: 2px; margin-right: 6px; vertical-align: middle; }}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------------------------------------ composants
def header(eyebrow, title, sub=''):
    st.markdown(f'<div class="hdr"><div class="eyebrow">{eyebrow}</div><h1>{title}</h1>'
                + (f'<div class="sub">{sub}</div>' if sub else '') + '</div>', unsafe_allow_html=True)


def section(title, hint=''):
    st.markdown(f'<div class="sec"><span class="t">{title}</span>'
                + (f'<span class="h">{hint}</span>' if hint else '') + '</div>', unsafe_allow_html=True)


def kpis(items):
    """items : liste de dicts {l: libellé, v: valeur, u: unité (petit), s: explication, tone: 'warm'|'accent'|''}."""
    fr = lambda s: str(s).replace('.', ',')   # virgule décimale
    cells = ''.join(f'<div class="kpi {it.get("tone", "")}"><div class="l">{it["l"]}</div>'
                    f'<div class="v">{fr(it["v"])}' + (f'<small>{fr(it["u"])}</small>' if it.get('u') else '') + '</div>'
                    + (f'<div class="s">{it["s"]}</div>' if it.get('s') else '') + '</div>' for it in items)
    st.markdown(f'<div class="kpis" style="grid-template-columns: repeat({len(items)}, 1fr)">{cells}</div>',
                unsafe_allow_html=True)


def callout(text, kind='info'):
    st.markdown(f'<div class="call {kind}">{text}</div>', unsafe_allow_html=True)


def short_name(name, prefixes=('org.apache.tools.ant.', 'org.apache.camel.', 'org.apache.')):
    """Nom de classe lisible : paquet en gris, nom de la classe en clair."""
    s = str(name)
    for p in prefixes:
        if s.startswith(p):
            s = s[len(p):]
            break
    if '.' in s:
        pk, cl = s.rsplit('.', 1)
        return (f'<div class="nmw" title="{html.escape(str(name))}"><span class="cl">{html.escape(cl)}</span>'
                f'<span class="pk">{html.escape(pk)}</span></div>')
    return f'<div class="nmw" title="{html.escape(str(name))}"><span class="cl">{html.escape(s)}</span></div>'


def bar(v, vmax=1.0, fmt='{:.2f}'):
    w = 0 if vmax <= 0 or pd.isna(v) else max(0.0, min(1.0, float(v) / vmax)) * 100
    return f'<div class="bar"><div class="tr"><div class="fl" style="width:{w:.1f}%"></div></div><span class="vl">{fmt.format(v).replace('.', ',')}</span></div>'


def chip(text, kind):
    return f'<span class="chip {kind}">{text}</span>'


def table(rows, columns, height=430, rank=True, best_row=None):
    """rows : DataFrame ; columns : liste (titre, fonction(row) -> html, classe css)."""
    head = ('<th></th>' if rank else '') + ''.join(f'<th class="{c}">{t}</th>' for t, _, c in columns)
    body = []
    for i, (_, r) in enumerate(rows.iterrows(), 1):
        cls = ' class="best"' if best_row is not None and best_row(r) else ''
        body.append(f'<tr{cls}>' + (f'<td class="rk">{i}</td>' if rank else '')
                    + ''.join(f'<td class="{c}">{f(r)}</td>' for _, f, c in columns) + '</tr>')
    st.markdown(f'<div class="tblwrap" style="max-height:{height}px"><table class="tbl"><thead><tr>{head}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody></table></div>', unsafe_allow_html=True)


def chart(c, height=320):
    """Applique les couleurs du thème courant à un graphique Altair et l'affiche."""
    T = theme()
    c = (c.properties(height=height, background='transparent')
         .configure(font=SANS)
         .configure_view(stroke=None)
         .configure_axis(labelColor=T['muted'], titleColor=T['muted'], gridColor=T['grid'], domainColor=T['rule'],
                         tickColor=T['rule'], labelFontSize=12, titleFontSize=12, titleFontWeight=500)
         .configure_legend(labelColor=T['text'], titleColor=T['muted'], labelFontSize=12, orient='bottom', title=None,
                           symbolStrokeWidth=3))
    st.altair_chart(c, theme=None, width='stretch')


def effort_chart(curves, budget, height=330):
    """curves : liste (libellé, DataFrame trié dans l'ordre d'inspection avec colonnes loc et defectueuse, couleur)."""
    T = theme()
    frames, dom, rng = [], [], []
    for lab, s, col in curves:
        tot = max(1, s['defectueuse'].sum())
        frames.append(pd.DataFrame({'x': np.r_[0, 100 * s['loc'].cumsum() / max(1, s['loc'].sum())],
                                    'y': np.r_[0, 100 * s['defectueuse'].cumsum() / tot], 'ordre': lab}))
        dom.append(lab); rng.append(T[col] if col in T else col)
    frames.append(pd.DataFrame({'x': [0, 100], 'y': [0, 100], 'ordre': 'Hasard'})); dom.append('Hasard'); rng.append(T['faint'])
    c = pd.concat(frames)
    color = alt.Color('ordre:N', scale=alt.Scale(domain=dom, range=rng))
    hover = alt.selection_point(nearest=True, on='pointerover', fields=['x'], empty=False)
    base = alt.Chart(c).encode(x=alt.X('x:Q', title='Lignes de code inspectées (%)', scale=alt.Scale(domain=[0, 100])),
                               y=alt.Y('y:Q', title='Défauts trouvés (%)', scale=alt.Scale(domain=[0, 100])), color=color)
    lines = base.mark_line(strokeWidth=2.5).encode(
        strokeDash=alt.condition(alt.datum.ordre == 'Hasard', alt.value([4, 4]), alt.value([1, 0])))
    pts = base.mark_point(size=70, filled=True).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip('ordre:N', title='Ordre'), alt.Tooltip('x:Q', format='.1f', title='% du code'),
                 alt.Tooltip('y:Q', format='.1f', title='% des défauts')]).add_params(hover)
    band = alt.Chart(pd.DataFrame({'a': [0], 'b': [budget]})).mark_rect(opacity=.08, color=T['warm']).encode(x='a:Q', x2='b:Q')
    rule = alt.Chart(pd.DataFrame({'x': [budget]})).mark_rule(color=T['warm'], strokeDash=[3, 3], size=1.5).encode(x='x:Q')
    label = alt.Chart(pd.DataFrame({'x': [budget], 'y': [4], 't': [f'budget {budget:.0f} %']})).mark_text(
        align='left', dx=6, color=T['warm'], fontSize=12, fontWeight=600).encode(x='x:Q', y='y:Q', text='t:N')
    chart(band + lines + pts + rule + label, height)


def sidebar_help(text):
    st.sidebar.markdown(f'<div class="side-help">{text}</div>', unsafe_allow_html=True)

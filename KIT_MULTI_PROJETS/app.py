"""PRIORITEST-STAR — application (Streamlit). Lancement : streamlit run app.py

Quatre pages (dossier views/) : Accueil, Priorisation (STAR-R sur Ant), Prédiction des bugs (modèles classiques),
Modèle final (étape 5, huit projets). Le style commun et le mode sombre sont dans ui.py.
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import ui  # noqa: E402

st.set_page_config(page_title='PRIORITEST-STAR', page_icon='🎯', layout='wide', initial_sidebar_state='expanded')

pages = [
    st.Page('views/accueil.py', title='Accueil', icon=':material/home:', default=True),
    st.Page('views/priorisation.py', title='Priorisation', icon=':material/format_list_numbered:'),
    st.Page('views/prediction.py', title='Prédiction des bugs', icon=':material/bug_report:'),
    st.Page('views/analyse_code.py', title='Analyser du code', icon=':material/code:'),
    st.Page('views/modele_final.py', title='Modèle final (8 projets)', icon=':material/verified:'),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown('<div class="brand">PRIORITEST-STAR<small>Quelles classes Java tester en premier ?</small></div>',
                unsafe_allow_html=True)
    st.write('')
    ui.theme_toggle()
ui.sidebar_help('<b>Comment lire les résultats</b><br>On inspecte les classes de haut en bas de la liste jusqu\'à '
                'épuiser le budget (en % des lignes de code). <b>Rappel</b> : part des défauts trouvés. '
                '<b>Précision</b> : part des classes inspectées qui ont vraiment un défaut.<br><br>'
                'EMSI Marrakech · PFA Data &amp; IA · 2026')

nav.run()

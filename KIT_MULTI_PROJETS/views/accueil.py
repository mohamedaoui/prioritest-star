"""Page d'accueil : à quoi sert l'outil, comment s'en servir, ce que le projet a trouvé."""
import streamlit as st

import ui

T = ui.setup()
ui.header('Projet de fin d\'année · EMSI Marrakech',
          'Quelles classes Java tester en premier ?',
          "Le temps de test est limité. PRIORITEST-STAR classe les classes d'une version selon leur risque de contenir "
          "un défaut, pour trouver le plus de défauts possible en lisant le moins de code possible.")

ui.section('Trois pages, trois usages')
st_cards = [
    ('1 · Priorisation', 'Préparer une campagne de test',
     "Choisissez un budget (par exemple 20 % des lignes de code) : la page liste les classes à inspecter, dans "
     "l'ordre, et montre combien de défauts on trouve avec ce budget."),
    ('2 · Prédiction des bugs', 'Vérifier une version ou une classe',
     "Probabilité de bug pour chaque classe d'Ant, ou pour vos propres métriques (CSV ou saisie). Le seuil de "
     "décision est réglable."),
    ('3 · Modèle final', 'Comparer sur huit projets',
     "Les modèles retenus après la validation, sur Ant, Camel et six projets réservés qui n'ont servi à aucun "
     "choix. Comparaison directe avec la régression logistique."),
]
st.markdown('<div class="cards">' + ''.join(
    f'<div class="card"><div class="n">{n}</div><h3>{t}</h3><p>{p}</p></div>' for n, t, p in st_cards) + '</div>',
    unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
c1.page_link('views/priorisation.py', label='Ouvrir la priorisation', icon=':material/arrow_forward:')
c2.page_link('views/analyse_code.py', label='Analyser mon code Java', icon=':material/arrow_forward:')
c3.page_link('views/modele_final.py', label='Ouvrir le modèle final', icon=':material/arrow_forward:')

ui.section('Ce que le projet a trouvé', 'validation demandée par l\'encadrante, étape par étape')
st.markdown(f"""<div class="cards">
<div class="card"><div class="big">×2,5</div><h3>L'ordre d'inspection compte le plus</h3>
<p>Trier par <b>risque par ligne de code</b> trouve 2,5 fois plus de défauts à 20 % du code que le tri par risque
brut : les petites classes risquées passent en premier.</p></div>
<div class="card"><div class="big">+0,04 à +0,09</div><h3>L'historique Git aide la détection</h3>
<p>Sur toutes les classes d'Ant et de Camel, l'activité de modification (commits, lignes changées) améliore la
précision moyenne (AP) de tous les classifieurs.</p></div>
<div class="card"><div class="big blue">≈ 0</div><h3>Une référence simple reste la plus stable</h3>
<p>Sur six projets réservés, aucun modèle ne bat de façon fiable la régression logistique sur les 20 métriques.
C'est le modèle recommandé, complété par ExtraTrees quand Git est disponible.</p></div>
</div>""", unsafe_allow_html=True)

ui.callout("<b>À savoir.</b> Il s'agit d'une <b>détection</b> des défauts de la version observée (les métriques de la "
           "version servent à trouver ses défauts), pas d'une prévision de la version suivante. Les labels "
           "« défaut » viennent du jeu public PROMISE.", 'info')

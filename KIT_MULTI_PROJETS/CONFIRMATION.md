# Étape 5 — confirmation sur six projets réservés (11/12/2026)

Branche `etape3`. Fiche de remarques, §5. Protocole versionné **avant** tout résultat :
[`PROTOCOLE_CONFIRMATION.md`](PROTOCOLE_CONFIRMATION.md) (commit 9517b90). Tableaux complets :
[`CONFIRMATION_TABLES.md`](CONFIRMATION_TABLES.md). Script : `confirm.py`.

## Ce qui a été fait

- **Six projets réservés**, jamais utilisés pour un choix aux étapes 1 à 4 : Xalan, Xerces, POI, Synapse, Velocity
  et Log4j.
- Leurs dépôts Apache ont été clonés jusqu'au tag de chaque version PROMISE. Les variables Git et le graphe
  d'imports sont extraits comme pour Ant et Camel.
- Ivy et Lucene sont exclus, faute de tags correspondant aux versions PROMISE.
- **Mêmes règles qu'aux étapes 3b et 4** :
  - toutes les classes de la version de test ;
  - réglage sur l'avant-dernière version, puis réentraînement ;
  - 10 graines ;
  - écarts appariés (bootstrap 2 000 tirages).
- **Huit modèles fixés à l'avance.** Les deux principaux sont ExtraTrees sur les trois vues (ET / S+E+G) et la
  fusion de l'étape 4. Pour la fusion, la variante est choisie par la règle du protocole : adapt + SupCon +
  alignement pondéré. Ses coefficients sont réglés sur chaque projet.

## Avertissement sur les données de test

| Projet | Test | Classes | Défectueuses | Source Git retrouvé |
|---|---|---|---|---|
| Xalan | 2.7 | 909 | 898 (99 %) | 99 % |
| Xerces | 1.4.4 | 588 | 437 (74 %) | 35 % |
| POI | 3.0 | 442 | 281 (64 %) | 99 % |
| Synapse | 1.2 | 256 | 86 (34 %) | 100 % |
| Velocity | 1.6 | 229 | 78 (34 %) | 100 % |
| Log4j | 1.2 | 205 | 189 (92 %) | 83 % |

Dans Xalan 2.7 et Log4j 1.2, presque toutes les classes sont étiquetées défectueuses. C'est une propriété connue de
ces versions PROMISE. Tout modèle y obtient une AP proche de 1, et les écarts en AP n'y disent presque rien : un écart
de +0,002 y est « significatif ». Sur Xerces 1.4.4, le source de 65 % des classes n'est pas retrouvé au tag. Les
projets les plus informatifs sont donc Synapse, Velocity et POI. Ce constat ne modifie pas le protocole : tous les
résultats sont donnés.

## Résultats des hypothèses

| Hyp. | Comparaison | Métrique | Moyenne des 6 projets [IC 95 %] | p (bootstrap) | Projets > 0 | p (Wilcoxon) | Verdict |
|---|---|---|---|---|---|---|---|
| H1 | ET / S+E+G vs LR / S | AP | −0,006 [−0,029 ; +0,016] | 0,54 | 3/6 | 0,84 | **non confirmée** |
| H2 | ET / S+E+G vs LR / S | R@20 % LOC | +0,003 [−0,013 ; +0,015] | 0,92 | 3/6 | 0,84 | **non confirmée** |
| H3a | ET / S+E+G vs ET / S | AP | +0,025 [+0,006 ; +0,044] | 0,012 | 5/6 | 0,31 | confirmée en moyenne, pas projet par projet |
| H3b | ET / S+E+G vs ET / S | R@20 % LOC | +0,030 [+0,013 ; +0,041] | < 0,001 | 3/6 | 0,44 | confirmée en moyenne, pas projet par projet |
| H4 | Fusion vs ET / S+E+G | AP | +0,012 [−0,005 ; +0,031] | 0,17 | 4/6 | 0,84 | **non confirmée** |

Écarts par projet (AP ; p entre parenthèses) :

| Comparaison | Xalan | Xerces | POI | Synapse | Velocity | Log4j |
|---|---|---|---|---|---|---|
| H1 : ET / S+E+G vs LR / S | +0,002 (<0,001) | −0,012 (0,48) | **−0,074 (0,011)** | −0,009 (0,71) | +0,048 (0,41) | +0,009 (0,44) |
| H3a : ET / S+E+G vs ET / S | +0,001 (0,009) | +0,029 (0,031) | **−0,070 (<0,001)** | +0,002 (0,87) | **+0,185 (<0,001)** | +0,007 (0,51) |
| H4 : Fusion vs ET / S+E+G | +0,000 (0,006) | **+0,134 (<0,001)** | −0,029 (0,23) | +0,018 (0,50) | −0,052 (0,17) | +0,003 (0,73) |

## Ce que l'on peut conclure

1. **Rien ne bat de façon fiable la régression logistique sur les 20 métriques.** Ni ExtraTrees enrichi (H1, H2) ni
   la fusion ne la dépassent en moyenne sur les six projets.
   - Fusion contre LR / S : +0,006 d'AP, −0,022 de rappel à 20 % des LOC et −0,016 de Popt, en moyenne.
   - Les gains d'Ant et de Camel (étape 3b) ne se transfèrent donc pas tels quels.
2. **L'enrichissement aide un même classifieur, mais pas partout.** À classifieur égal (ExtraTrees), ajouter
   l'historique Git, les variations et le graphe améliore l'AP en moyenne (+0,025, IC 95 % [+0,006 ; +0,044]) et le
   rappel à 20 % des LOC (+0,030).
   - L'effet dépend du projet : très fort sur Velocity (+0,185 d'AP) et sur Xerces au rappel (+0,144), nul sur
     Synapse, négatif sur POI (−0,070).
   - Avec six projets, le test de Wilcoxon ne peut pas conclure (p = 0,31).
   - Autrement dit, les nouvelles informations compensent surtout la faiblesse d'ExtraTrees sur les seules
     métriques. Avec la régression logistique, elles n'apportent rien en moyenne.
3. **La fusion adaptative n'est pas meilleure qu'ExtraTrees avec les mêmes vues** (+0,012, p = 0,17).
   - Elle gagne nettement sur Xerces (+0,134), où le masquage des vues sert, puisque 65 % des classes n'ont pas
     d'historique Git.
   - Elle s'effondre sur Velocity au rappel à 20 % des LOC (0,462 contre 0,654 pour ExtraTrees et 0,641 pour LR).
     C'est le comportement instable déjà vu à l'étape 4.
4. **POI est un contre-exemple net.** Toutes les variables ajoutées y dégradent les résultats (LR / S+E+G : 0,701
   contre 0,867).
   - Le graphe du chapitre précédent montrait déjà qu'il y nuisait.
   - Entre POI 2.5 et 3.0, l'activité Git est très différente : 136 commits dans la fenêtre de validation, contre 844
     dans celle du test. Le modèle réglé sur 2.5 se transfère mal.

## Modèle retenu

La règle du protocole retient la **fusion adaptative**, puisque l'écart moyen d'AP de H4 est positif. Cet écart
n'est pas significatif : la règle était trop faible, car elle n'exigeait pas de significativité. C'est la seule
leçon de méthode à tirer pour la suite. En pratique, la conclusion honnête est la suivante :

- **le modèle de référence reste la régression logistique sur les 20 métriques, triée par densité de risque** : c'est
  le modèle le plus stable entre projets (rang moyen 2,83 au rappel à 20 % des LOC, le meilleur des huit) ;
- **ExtraTrees sur les trois vues** est le meilleur choix quand l'historique Git est disponible et de qualité. Son rang
  moyen est de 3,33 au rappel et de 3,50 en Popt, et il est le plus régulier des modèles enrichis ;
- la fusion adaptative est une piste de recherche. Elle aide surtout quand des vues manquent (Xerces), mais elle doit
  être stabilisée avant tout usage.

Le tableau de bord (`pages/3_Modele_final.py`) affiche les trois modèles pour les huit projets.

## Reproduire

```bash
python confirm.py --project xalan --models all     # idem pour xerces, poi, synapse, velocity, log4j
python confirm.py --report                         # -> CONFIRMATION_TABLES.md, results/confirmation/summary.json
```

Pour la fusion, il faut d'abord avoir exécuté `adaptive_fusion.py` sur Ant et Camel : la variante est lue dans leurs
résultats.

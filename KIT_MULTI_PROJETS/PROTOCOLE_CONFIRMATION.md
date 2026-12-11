# Étape 5 — protocole de confirmation multi-projets (fixé AVANT tout résultat sur les projets réservés)

Ce fichier est versionné avant le premier lancement de `confirm.py`. Les projets ci-dessous n'ont servi à aucun
choix des étapes 1 à 4 (ni réglage, ni sélection de variables, ni choix d'architecture). Seuls Ant et Camel ont
servi au développement.

## Projets réservés

Six projets PROMISE dont l'historique Git a pu être reconstruit (tags officiels Apache) :

| Projet | Versions (entraînement / validation / test) | Tags Git |
|---|---|---|
| Xalan | 2.4–2.5 / 2.6 / 2.7 | xalan-j_2_4_0 … xalan-j_2_7_0 |
| Xerces | 1.1–1.2 / 1.3 / 1.4.4 | Xerces-J_1_1_0 … Xerces-J_1_4_4 |
| POI | 1.5–2.0 / 2.5 / 3.0 | REL_1_5_0, REL_2_0_RC1, REL_2_5_1, REL_3_0 |
| Synapse | 1.0 / 1.1 / 1.2 | 1.0, 1.1, 1.2 |
| Velocity | 1.4 / 1.5 / 1.6 | VEL_1_4, Velocity_1.5, 1.6 |
| Log4j | 1.0 / 1.1 / 1.2 | v_1_0, v_1_1, v1_2final |

Exclus faute de tags correspondant aux versions PROMISE : Ivy 1.x, Lucene 2.x, jEdit (hors GitHub Apache).
Limite connue avant les résultats : pour Xerces 1.4.4, le source de 208 des 588 classes seulement est retrouvé
au tag (les autres sont traitées comme « sans historique Git », signalées par l'indicateur `matched`).

## Population et partition

Toutes les classes de chaque version (classes nouvelles comprises), comme aux étapes 3b et 4. Réglage des
hyperparamètres sur la version de validation, réentraînement sur entraînement + validation, une seule évaluation
sur la version de test. 10 graines, probabilité moyenne.

## Modèles comparés (liste fermée)

| Nom | Classifieur | Entrées |
|---|---|---|
| `LR / S` | régression logistique | 20 métriques statiques (référence de tout le projet) |
| `ET / S`, `RF / S` | ExtraTrees, Random Forest | 20 métriques statiques |
| `ET / S+Git` | ExtraTrees | statiques + Git de base (configuration C3 de l'étape 3b) |
| `LR / S+E+G`, `ET / S+E+G`, `RF / S+E+G` | idem | trois vues de l'étape 4 : statique, évolutive (variations + Git), relationnelle (descripteurs du graphe d'imports) |
| `Fusion` | réseau à trois vues de l'étape 4 | la variante de fusion et de perte ayant la meilleure AP de validation moyenne sur Ant et Camel ; ses hyperparamètres (taux d'apprentissage, régularisation, époques, et λ, τ de la variante) sont réglés sur la validation de chaque projet réservé, avec la même grille |

Le **modèle retenu** pour la conclusion est `ET / S+E+G` si `Fusion` ne le bat pas (AP, écart apparié moyen sur
les six projets) ; sinon `Fusion`.

## Hypothèses et tests

- H1 (gain global) : `ET / S+E+G` > `LR / S` en AP.
- H2 (gain sur l'effort) : `ET / S+E+G` > `LR / S` en rappel à 20 % des LOC.
- H3 (apport des données, classifieur constant) : `ET / S+E+G` > `ET / S` en AP et en rappel à 20 % des LOC.
- H4 (apport de la fusion) : `Fusion` > `ET / S+E+G` en AP.

Pour chaque projet : écart apparié et bootstrap sur les classes (2 000 tirages). Sur l'ensemble : écart moyen
des six projets avec un bootstrap stratifié par projet (les classes sont retirées dans chaque projet), nombre de
projets où l'écart est positif, et test de Wilcoxon apparié sur les six écarts (puissance faible : avec six
projets, la plus petite p bilatérale possible est 0,031). Classement : rang moyen de chaque modèle sur les six
projets (AP, puis R@20).

Tous les résultats sont rapportés, y compris défavorables. Aucune ligne de ce protocole n'est modifiée après le
lancement ; un écart éventuel serait signalé dans `CONFIRMATION.md`.

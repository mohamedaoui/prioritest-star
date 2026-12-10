# Étape 1 de la fiche de remarques — corrections (10/12/2026)

Réponse au §1 de la fiche « Remarques_PRIORITEST_STAR » (Dr Ouedrhiri, 07/12/2026). Aucun modèle n'a été
réentraîné : les tableaux sont recalculés à partir des scores de test déjà sauvegardés.

```bash
python corrections_etape1.py      # ~3 min sur CPU -> CORRECTIONS_ETAPE1_TABLES.md, results/corrections_etape1/
```

Les tableaux complets (AP, rappel à 10/20/30 % des LOC, Popt, écarts appariés contre LR et entre étapes) sont dans
[`CORRECTIONS_ETAPE1_TABLES.md`](CORRECTIONS_ETAPE1_TABLES.md). L'article IEEE (`rapport/article_ieee/main.tex`) est corrigé en conséquence.

## Remarque 1 — Populations d'Ant (65,1 % contre 76,7 %)

Ce sont **deux études sur deux populations différentes**. Elles ne sont pas comparables entre elles.

| Étude | Données | Règle | Test | Défectueuses | Classe majoritaire |
|---|---|---|---|---|---|
| Priorisation STAR | Kit, fenêtres de 3 versions | classes présentes en v−2, v−1 et v | Ant 1.7 : 292 classes sur 745 | 102 | 65,1 % |
| Classification, test aléatoire | CSV PROMISE 1.3 → 1.7 (1 692 lignes) | doublon = 20 métriques **et** label identiques, toutes versions confondues → 1 497 lignes | 20 % stratifié : 300 classes | 70 | 76,7 % |
| Classification, test temporel | entraînement 1.3–1.6, test 1.7 | doublons retirés séparément dans 1.3–1.6 et dans 1.7 | Ant 1.7 : 724 classes | 166 | 77,1 % |

Points à signaler :
- Le test aléatoire mélange les versions : une même classe peut être en entraînement (version 1.5) et en test
  (version 1.7). **Le test temporel est la mesure réaliste.**
- Ces deux tests de classification ont été consultés plusieurs fois pendant le développement (v1 → v4 et TCN). Pour une
  confirmation propre, il faudra réserver de nouvelles versions ou d'autres projets (fiche §5).
- L'expérience « TCN comme variable » (86,0 %) existait seulement sur le PC. Elle est maintenant dans le dépôt :
  `classic_ml/tcn_features.py`, `TCN_FEATURE_RESULTS.md`, `results/classic_ml_tcn/ant/`.

## Remarque 2 — Tableau Camel (0,086 contre 0,046)

**Cause :** la colonne AP de l'article donnait la moyenne des AP des 10 graines (A3 : 0,498), alors que l'écart
contre LR était calculé sur l'ensemble des 10 graines (A3 : 0,538 − 0,452 = 0,086). Deux bases différentes dans le
même tableau. Le même mélange existait dans le tableau d'Ant (AP moyenne + IC de l'ensemble).

**Second problème trouvé :** les scores « ensemble » sauvegardés sont des **rangs moyens**, pas des probabilités.
Diviser un rang par les LOC ne respecte pas la règle commune s = p / max(1, LOC). Tous les tableaux utilisent
maintenant **la probabilité moyenne des 10 graines**, pour tous les modèles.

**Tableau corrigé (Camel 1.6, 565 classes, 127 défectueuses) — A2 et A4 réintroduits :**

| Modèle | AP | ΔAP vs LR [IC 95 %], p | Rappel@20 % LOC | Popt |
|---|---|---|---|---|
| A2 TCN + BCE | 0,507 | +0,056 [+0,001 ; +0,110], 0,047 | 0,567 | 0,810 |
| A3 + graphe | 0,533 | +0,081 [+0,015 ; +0,146], 0,015 | 0,528 | 0,796 |
| A4 + fusion cosinus | 0,542 | +0,091 [+0,026 ; +0,158], 0,007 | 0,528 | 0,777 |
| A5 + InfoNCE | 0,539 | +0,087 [+0,029 ; +0,147], 0,002 | 0,520 | 0,814 |
| A6 + RankNet | 0,501 | +0,049 [−0,016 ; +0,112], 0,13 | 0,465 | 0,706 |
| Régression logistique | 0,452 | — | 0,559 | 0,784 |
| Mélange STAR + LR + ET | 0,517 | +0,066 [+0,020 ; +0,112], 0,006 | 0,559 | 0,803 |

**Ce qui change dans les conclusions :**
1. Sur Camel, le gain contre LR existe **dès le TCN seul** (A2). L'ajout du graphe (A2 → A3) n'est **pas
   significatif** : +0,025 [−0,022 ; +0,075], p = 0,30. L'article attribuait le gain au graphe : c'est retiré.
2. **Sous budget, aucun modèle ne dépasse LR** au rappel à 20 % des LOC, ni sur Camel ni sur Ant. Le gain de STAR
   porte sur la détection (AP), pas encore sur la priorisation.
3. RankNet dégrade nettement sur Camel (A5 → A6 : −0,038 d'AP, p = 0,007 ; −0,108 de Popt, p < 0,001).

## Remarque 3 — InfoNCE, tête de classement, score utilisé

- Le code (`src/model.py`, `cross_view_infonce`) utilise bien l'InfoNCE **symétrique** : moyenne des deux
  directions temporelle → structurelle et inverse. L'équation de l'article n'en montrait qu'une ; elle est corrigée.
- La tête de classement s_i n'est entraînée et utilisée que dans A6 (RankNet). Partout ailleurs, et dans tous les
  tableaux corrigés, le score de risque est p_i = σ(r_i), moyenné sur les 10 graines. C'est maintenant écrit dans l'article.
- RankNet est conservé uniquement comme ablation.

## Remarque 4 — Interprétabilité et intervalles

- La phrase « retenue pour l'interprétabilité » (poids de fusion proches de 0,5) est retirée. L'article dit
  maintenant que l'apport d'une vue doit être mesuré par retrait de vue et écarts appariés.
- La phrase « l'IC de ±0,07 ne permet pas de détecter un effet inférieur à 0,03 » est retirée. Tous les tableaux
  donnent des **écarts appariés** (bootstrap sur les classes, 2 000 tirages) avec leur IC.
- Le « RankNet dégrade sur Ant, p = 0,049 » venait d'un Wilcoxon sur les 10 graines (variabilité
  d'entraînement). Sur les classes, le même écart donne p = 0,40. L'article donne maintenant les deux.

## Reste à faire avant l'étape 2

- Reporter ces corrections dans le rapport complet (`rapport/rapport_prioritest_star.tex`) et dans les projets Overleaf.
- Validation de l'encadrante, puis étape 2 : reproduction de Rhazi et al. sur les mêmes partitions.

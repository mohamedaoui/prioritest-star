# Étape 2 de la fiche — Rhazi et al. reproduit sur nos partitions (11/12/2026)

Branche `etape2-rhazi`. À présenter à l'encadrante **après** la validation de l'étape 1.

## Ce qui a été reproduit

`rhazi.py` suit l'algorithme 1 et le tableau 5 de Rhazi et al. (2026) :

- projection de chaque métrique en dimension 64, LayerNorm ;
- attention inter-échantillons à 4 têtes (les classes forment la séquence), LayerNorm ;
- similarité cosinus de Frobenius ;
- perte Cosine Embedding (marge 0,5) sur toutes les paires ; Adam (lr 10⁻³) ; SMOTE sur l'entraînement ;
- inférence en deux passes séparées (entraînement et test ne sont jamais mélangés dans l'attention), vote pondéré des
  N voisins d'entraînement les plus similaires.

Ce qui diffère de l'article, pour une comparaison équitable :

| Point | Article | Ici |
|---|---|---|
| Partition | aléatoire dans une version | chronologique : Ant 1.5 → 1.6 → 1.7 ; Camel 1.4 → 1.6 |
| Classes | toutes les classes de la version | la même fenêtre stricte que STAR et les références (mêmes classes, même ordre, vérifié) |
| Réglage | grid search, N par graine | N et nombre d'époques choisis sur la validation (Ant) ou 3 plis de la version d'entraînement (Camel), comme tous les autres modèles ; D, têtes, marge, lr = tableau 5 |
| Score | décision par vote | score continu p = Σ sim·y / Σ |sim| sur les N voisins (le vote revient à p > 0,5), pour AP et le tri p / LOC |
| Graines | 9 | 10, scores moyennés |

Réglages retenus (`results/rhazi/*/tuning.json`) : Ant, 20 métriques : N = 71, 10 époques (validation plate pour N ≥ 21 :
0,658 → 0,660) ; Ant + variations : N = 41, 50 époques ; Camel : N = 71. Sur Ant, l'AP de validation baisse quand
l'entraînement contrastif se prolonge : avec 118 classes d'entraînement, la perte surapprend vite.

## Résultats (test, probabilité moyenne de 10 graines)

Tableaux complets : [`RHAZI_RESULTS_ANT.md`](RHAZI_RESULTS_ANT.md), [`RHAZI_RESULTS_CAMEL.md`](RHAZI_RESULTS_CAMEL.md).

| Modèle | Ant AP | Ant R@20 % LOC | Ant Popt | Camel AP | Camel R@20 % LOC | Camel Popt |
|---|---|---|---|---|---|---|
| Régression logistique | 0,798 | 0,324 | 0,714 | 0,452 | 0,559 | 0,784 |
| Random Forest | 0,810 | 0,363 | 0,750 | 0,479 | 0,559 | 0,781 |
| STAR A5 | 0,805 | 0,294 | 0,718 | **0,539** | 0,520 | **0,814** |
| **Rhazi (20 métriques)** | **0,828** | **0,363** | **0,755** | 0,440 | 0,551 | 0,778 |
| Rhazi (+ variations) | 0,800 | 0,314 | 0,724 | 0,374 | 0,543 | 0,771 |

Écarts appariés (bootstrap sur les classes) :

- **Ant : Rhazi bat STAR A5** au rappel à 20 % des LOC (+0,069, p = 0,037) et en Popt (+0,038, p = 0,039) ; en AP,
  +0,023 (p = 0,19). Il bat la régression logistique en Popt (+0,042, p = 0,027) et fait jeu égal avec Random Forest.
- **Camel : STAR A5 bat Rhazi** en AP (+0,098, p = 0,001) et en Popt (+0,036, p = 0,025), pas au rappel à 20 % des
  LOC (p = 0,66). Rhazi y fait jeu égal avec la régression logistique.
- Ajouter les variations entre versions **dégrade** Rhazi (Ant : −0,031 de Popt, p = 0,043 ; Camel : −0,066 d'AP,
  p = 0,025).
- Sur Ant 1.7, le F1 pondéré de Rhazi est de 0,828, contre 0,868 annoncé dans l'article sur Ant 1.6 avec un découpage
  aléatoire : l'écart est cohérent avec le passage à une évaluation chronologique.

## Lecture

1. Il n'y a pas de gagnant unique : Rhazi est le meilleur sur Ant, STAR le meilleur sur Camel. Comme pour le graphe,
   l'avantage dépend du projet. Cela renforce la consigne de la fiche : confirmer sur plusieurs versions et projets.
2. Sur Ant, la contribution de STAR (fusion de vues temporelle et structurelle) ne bat pas une méthode
   de similarité entre classes sur les seules métriques statiques. Il faut le dire.
3. Rhazi ne tire pas profit des variations entre versions alors que STAR et les arbres les utilisent : l'attention
   inter-échantillons sur 40 variables semble surapprendre avec si peu de classes.

## Limites et suite

- N = 71 est au bord de la grille, mais la validation est plate à partir de N = 21 (écart < 0,005).
- L'attention au test se fait entre classes de test (comme dans l'article) : pas de fuite de labels, mais le score
  d'une classe dépend des autres classes de la même version.
- **Rhazi enrichi par Git** (demandé par la fiche) : les métriques Git n'existent aujourd'hui que pour l'étude de
  classification (toutes les classes d'Ant), pas pour les fenêtres STAR. Elles seront calculées pour ces fenêtres à
  l'étape 3, puis Rhazi et STAR seront comparés avec ces mêmes entrées.
- POI reste à faire (même script : `python rhazi.py --project poi`).

```bash
python rhazi.py --project ant --features static          # ~1 min
python rhazi.py --project ant --features static+delta    # ~25 min (CPU)
python rhazi.py --project camel --features static        # ~10 min
python compare_rhazi.py --project ant
python compare_rhazi.py --project camel
```

## Rhazi enrichi par Git et le graphe (fiche §4.6) — toutes les classes d'Ant 1.7

`rhazi_full.py` : même population et mêmes trois vues que l'étape 4 (745 classes, 166 défectueuses). Rhazi statique
(20 métriques, D = 64) contre Rhazi enrichi (statique + variations et Git + descripteurs du graphe, 97 variables ;
D ramené à 16 pour tenir sur CPU, écart documenté à l'article). N et époques réglés sur Ant 1.6, 10 graines.

| Modèle | N / époques | AP | R@20 % LOC | Popt |
|---|---|---|---|---|
| Rhazi statique | 51 / 10 | 0,472 | 0,247 | 0,612 |
| Rhazi enrichi | 71 / 200 | 0,611 | 0,277 | 0,624 |

- **L'enrichissement aide fortement Rhazi** : +0,138 d'AP (IC 95 % [+0,075 ; +0,190], p < 0,001) ; le rappel à 20 %
  des LOC (+0,030, p = 0,16) et Popt (+0,012, p = 0,12) ne bougent pas significativement.
- Sur la population complète, Rhazi statique est bien en dessous de la régression logistique sur les mêmes 20
  métriques (AP 0,609, `GIT_ABLATION_ANT_FULL.md`) : la similarité entre classes se transfère mal aux classes
  nouvelles. Enrichi, il rejoint seulement ce niveau, sous ExtraTrees (0,619) et la fusion de l'étape 4 (0,641).
- Le gain vient donc bien des nouvelles informations (même méthode, mêmes classes), ce que demandait la fiche.
- Camel : non exécuté jusqu'au bout (plus de 2 h 30 de calcul pour Ant sur 2 cœurs ; Camel est plus grand).
  Relancer : `python rhazi_full.py --project camel`.

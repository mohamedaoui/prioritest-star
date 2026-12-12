# Étape 3a — Le TCN apporte-t-il plus que les variations entre versions ? (11/12/2026)

Branche `etape3`. Réponse à la question du mail du 07/12 et à la fiche (§3, configurations T0 à T3).

## Protocole

- **Mêmes classes** que STAR et Rhazi : fenêtres strictes, Ant (1.5 → 1.6 → test 1.7, 292 classes) et Camel
  (1.4 → test 1.6, 565 classes).
- **Mêmes classifieurs** pour toutes les configurations : régression logistique, ExtraTrees, Random Forest, petit MLP
  (32 neurones). Hyperparamètre choisi par AP sur la validation (Ant) ou 3 plis de la version d'entraînement (Camel).
- **Seules les variables temporelles changent** :

| Config. | Variables temporelles (en plus des 20 métriques de la version cible) |
|---|---|
| T0 | aucune |
| T1 | les métriques des deux versions précédentes (concaténation brute) |
| T2 | les deux différences x_t − x_{t−1} et x_{t−1} − x_{t−2} |
| T3 | la représentation z_T (32 nombres) du TCN de STAR |
| T3s | le seul score de risque du TCN (l'intégration du mail du 05/12) |

- **TCN sans fuite** : configuration A2 déjà réglée sans le test ; pour les classes d'entraînement, z_T et le score
  sont calculés hors pli (5 plis) ; pour la validation et le test, par un TCN entraîné sur tout l'entraînement.
- 10 graines (un TCN et un classifieur par graine), probabilités moyennées ; écarts appariés contre T0 (bootstrap sur
  les classes, 2 000 tirages).

Tableaux complets : [`TCN_VS_DELTAS_ANT.md`](TCN_VS_DELTAS_ANT.md), [`TCN_VS_DELTAS_CAMEL.md`](TCN_VS_DELTAS_CAMEL.md).
Relancer : `python tcn_vs_deltas.py --project ant` (~4 min), `--project camel` (~5 min).

## Résultats (rappel des classes défectueuses à 20 % des LOC, et AP)

| Classifieur | Projet | T0 | T1 | T2 | T3 | T3s |
|---|---|---|---|---|---|---|
| Régression logistique | Ant | 0,304 / 0,799 | 0,324 / 0,780 | 0,304 / 0,777 | 0,324 / 0,778 | 0,304 / 0,803 |
| Random Forest | Ant | 0,314 / 0,802 | 0,324 / 0,807 | 0,353 / 0,812 | 0,314 / 0,793 | 0,314 / 0,803 |
| ExtraTrees | Ant | 0,324 / 0,805 | 0,343 / 0,816 | 0,314 / 0,811 | 0,324 / 0,802 | 0,343 / 0,802 |
| Régression logistique | Camel | 0,535 / 0,438 | 0,567 / 0,436 | 0,535 / 0,407 | 0,535 / 0,485 | 0,528 / 0,420 |
| Random Forest | Camel | 0,583 / 0,504 | 0,575 / 0,511 | 0,559 / 0,432 | 0,567 / 0,473 | 0,583 / 0,486 |
| ExtraTrees | Camel | 0,591 / 0,520 | 0,591 / 0,527 | 0,575 / 0,465 | 0,567 / 0,480 | 0,551 / 0,494 |

Format : rappel à 20 % des LOC / AP.

## Ce que l'on peut conclure

1. **Avec un bon classifieur (LR, ExtraTrees, Random Forest), aucune variable temporelle n'améliore significativement
   le rappel à 20 % des LOC** sur Ant ni sur Camel. Aucun écart contre T0 n'est significatif sur cette métrique.
2. **Le TCN ne fait pas mieux que l'historique brut au total.** Comparaisons directes (écarts appariés) :
   - sur Ant, aucun écart significatif entre T3/T3s et T1/T2, quel que soit le classifieur ;
   - sur Camel, le TCN dépasse les différences explicites en AP avec la régression logistique (T3 contre T2 :
     +0,078, p < 0,001) et avec Random Forest (T3s contre T2 : +0,053, p = 0,046). Mais T2 y dégrade le modèle
     par rapport à T0, et aucune version du TCN ne dépasse T0 de façon significative ;
   - sur Camel, la concaténation brute T1 fait mieux que le score du TCN (ExtraTrees : −0,033 d'AP pour T3s,
     p = 0,044 ; régression logistique : −0,015 de Popt, p = 0,046).

   Sur ces fenêtres à trois versions, l'encodage appris n'apporte donc rien de plus que les métriques de la version
   cible. Il est seulement moins nuisible que les différences sur Camel.
3. Certains ajouts **dégradent** l'AP : T2 sur Camel (Random Forest −0,072, p = 0,018 ; ExtraTrees −0,054,
   p = 0,035), T3 avec la régression logistique sur Ant (−0,022, p = 0,013).
4. Le seul gain net concerne le petit MLP, qui est très en dessous des autres classifieurs (AP 0,675 contre ≈ 0,80
   sur Ant). Le score du TCN y sert de raccourci, ce qui ne prouve pas un apport du TCN.
5. Une seule tendance positive mérite d'être suivie : la régression logistique avec z_T sur Camel (+0,047 d'AP,
   p = 0,055), sans gain sous budget.

## Lien avec les 86 % du mail du 05/12

Le gain annoncé (« historique » : +1 point ; « TCN comme variable » : +1 point) portait sur une autre population
(étude de classification, toutes les classes d'Ant, test aléatoire). Dans cette étude, l'« historique » contenait aussi
**le label de bug de la version précédente**, c'est-à-dire un historique de défauts, et pas seulement des variations de
métriques. Ici, à variables de défauts égales (aucune), les variations et le TCN n'apportent rien. Le gain venait donc
probablement des **défauts antérieurs**. C'est justement la famille de variables Git que la fiche demande d'étudier
en priorité (étape 3b).

## Conséquence pour la suite

- Le TCN peut rester comme extracteur de variables (l'encadrante l'accepte), mais il faut écrire qu'il n'apporte pas
  plus que les différences explicites sur nos données.
- La priorité devient l'**enrichissement Git** : activité, développeurs, défauts antérieurs, co-modification, avec une
  ablation par famille (étape 3b).

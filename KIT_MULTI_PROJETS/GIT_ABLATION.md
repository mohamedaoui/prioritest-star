# Étape 3b — Apport des variables Git, famille par famille (11/12/2026)

Branche `etape3`. Fiche de remarques, §2.

## Extraction (`classic_ml/git_features.py`)

- Dépôt Apache Ant complet (10 269 commits jusqu'à Ant 1.7). Pour la version R, seuls les commits antérieurs au tag
  de R sont utilisés ; le label PROMISE compte les défauts trouvés après la sortie : aucune correction postérieure
  n'entre dans les variables.
- Correspondance classe ↔ fichier par le chemin du paquet (renommages suivis), tests exclus ; une classe interne prend
  les statistiques de son fichier.
- **Couverture** : 99,2 à 99,7 % des classes par version (1.3 : 124/125 ; 1.5 : 292/293 ; 1.7 : 741/745) ; 100 % des
  classes des fenêtres. Un indicateur `matched` distingue un historique absent d'une absence de changement.
- Familles :

| Famille | Variables |
|---|---|
| Activité | commits, lignes ajoutées et supprimées (depuis la version précédente), commits au total, âge, jours depuis la dernière modification, fréquence des changements |
| Développeurs | auteurs (fenêtre et total), part de l'auteur principal (*code ownership*), entropie des contributions |
| Défauts antérieurs | commits correctifs (fenêtre et total), jours depuis la dernière correction, indicateur « au moins une correction » |
| Co-modification | fichiers modifiés avec la classe, commits communs, partenaires fréquents (≥ 3 commits communs) ; commits de plus de 30 fichiers Java ignorés (seuil fixé a priori) |

Les corrections sont repérées par les mots-clés du message de commit (*fix*, *bug*, numéro de PR ou de Bugzilla) :
c'est une heuristique, sans lien vers le gestionnaire de tickets.

## Protocole (`git_ablation.py`)

Mêmes 292 classes de test qu'avant (fenêtres strictes d'Ant 1.7), réglage sur 1.6, réentraînement sur 1.5 + 1.6,
10 graines, régression logistique, ExtraTrees et Random Forest. Écarts appariés contre C1 (bootstrap, 2 000 tirages).
Tableau complet : [`GIT_ABLATION_ANT.md`](GIT_ABLATION_ANT.md). Relancer : `python git_ablation.py --project ant`
(~8 min).

## Résultats (AP / rappel à 20 % des LOC)

| Configuration | LR | ExtraTrees | Random Forest |
|---|---|---|---|
| C1 statiques | 0,799 / 0,304 | 0,805 / 0,324 | 0,802 / 0,314 |
| C2 + variations | 0,777 / 0,304 | 0,811 / 0,314 | 0,812 / 0,353 |
| C3 + Git | 0,792 / 0,304 | 0,791 / 0,314 | 0,803 / 0,333 |
| C4 + variations + Git | 0,782 / 0,294 | 0,800 / 0,314 | 0,802 / 0,343 |
| C5 = C3 + défauts antérieurs + ownership | 0,794 / 0,304 | 0,799 / 0,314 | 0,804 / 0,343 |
| statiques + activité | 0,805 / 0,304 | 0,814 / 0,324 | 0,807 / 0,333 |
| statiques + développeurs | 0,806 / 0,304 | 0,801 / 0,333 | 0,789 / 0,324 |
| **statiques + défauts antérieurs** | **0,810** / 0,304 | **0,817** / **0,343** | **0,813** / 0,343 |
| statiques + co-modification | 0,786 / 0,284 | 0,794 / 0,324 | 0,800 / 0,343 |

## Lecture

1. **Aucune configuration Git n'améliore significativement l'AP ni le rappel à 20 % des LOC** sur ces classes.
   Les écarts au rappel sont de une à trois classes défectueuses sur 102.
2. **Les défauts antérieurs sont la famille la plus prometteuse** : seule famille qui donne la meilleure AP avec les
   trois classifieurs (+0,011 à +0,012 ; p de 0,09 à 0,12). C'est cohérent avec l'étude de classification, où le
   gain de l'« historique » venait du label de bug de la version précédente.
3. **La co-modification n'aide pas** : seule, elle baisse l'AP avec les trois classifieurs, et la retirer de
   l'ensemble l'améliore avec la régression logistique et ExtraTrees (+0,012 et +0,011, p = 0,09 et 0,08 ;
   +0,001 avec Random Forest). Selon la fiche, le graphe de co-modification n'est à construire
   que si son information marginale est démontrée : ce n'est pas le cas ici.
4. Ajouter plusieurs familles à la fois dilue le signal (C3 à C5 ≈ C1) : avec 285 classes d'entraînement, trop de
   variables corrélées à la taille.

## Suite : toutes les classes d'Ant 1.7, classes nouvelles comprises (`git_ablation_full.py`)

Les fenêtres ne gardent que les classes présentes dans trois versions consécutives (292 sur 745 pour Ant 1.7). Comme le
demande la fiche, la même ablation a été refaite sur **toutes** les classes : entraînement 1.3–1.5, validation 1.6,
réentraînement 1.3–1.6, test 1.7 (745 classes, 166 défectueuses, dont **395 classes nouvelles** et 50 défectueuses
parmi elles). Pour une classe nouvelle, la variation vaut 0 et un masque l'indique. Le label de bug de la version
précédente n'est pas utilisé (risque de fuite) : les défauts antérieurs viennent uniquement de Git.
Tableau complet : [`GIT_ABLATION_ANT_FULL.md`](GIT_ABLATION_ANT_FULL.md). Relancer : `python git_ablation_full.py` (~10 min).

| Configuration | LR : AP (ΔAP, p) | ExtraTrees : AP (ΔAP, p) | Random Forest : AP (ΔAP, p) |
|---|---|---|---|
| C1 statiques | 0,609 | 0,570 | 0,565 |
| C2 + variations | 0,638 (+0,029 ; 0,016) | 0,635 (+0,064 ; < 0,001) | 0,562 (−0,003 ; 0,85) |
| C3 + Git | 0,628 (+0,019 ; 0,036) | 0,622 (+0,051 ; 0,001) | 0,620 (+0,055 ; < 0,001) |
| **C4 + variations + Git** | **0,652 (+0,043 ; < 0,001)** | **0,644 (+0,074 ; < 0,001)** | **0,629 (+0,063 ; < 0,001)** |
| C5 = C4 + défauts antérieurs + ownership | 0,632 (+0,022 ; 0,017) | 0,625 (+0,055 ; < 0,001) | 0,624 (+0,059 ; < 0,001) |

1. **Sur la population complète, Git et les variations améliorent nettement la détection.** C4 est la meilleure
   configuration pour les trois classifieurs (+0,043 à +0,074 d'AP, p < 0,001). Les deux sources se cumulent.
2. **L'activité de modification est la famille qui porte le gain** : seule, elle ajoute +0,018 à +0,044 d'AP
   (p ≤ 0,016) ; la retirer de l'ensemble fait perdre de l'AP avec ExtraTrees (−0,012, p = 0,019) et Random Forest
   (−0,022, p < 0,001). Développeurs et défauts antérieurs apportent moins (+0,007 à +0,025) ; la co-modification
   n'aide qu'avec Random Forest (+0,029, p = 0,010). Ajouter les défauts antérieurs et l'ownership à C4 (C5) n'apporte rien de plus.
3. **Le gain porte sur la détection, pas sur la priorisation sous budget** : aucun écart de rappel à 20 % des LOC
   n'est significatif. Les seuls gains de Popt significatifs sont petits (régression logistique : +0,008 pour C4,
   p = 0,005).
4. **Les classes nouvelles restent le point dur** : leur AP reste autour de 0,30 quelle que soit la configuration,
   contre 0,75 à 0,80 pour les autres classes. Le gain vient des classes qui ont un historique, ce qui est logique.
5. **Pourquoi l'effet n'apparaissait pas sur les fenêtres** : sur des classes anciennes et stables, l'historique
   varie peu ; sur la population complète, il distingue les classes actives des classes figées.

## Confirmation sur Camel (toutes les classes de Camel 1.6)

Extraction Git sur l'historique d'Apache Camel jusqu'à la version 1.6 (2 994 commits) ; 96,7 à 100 % des classes
retrouvées. Entraînement 1.0–1.2, validation 1.4, test 1.6 (965 classes, 188 défectueuses, 108 nouvelles dont 17
défectueuses). Tableau complet : [`GIT_ABLATION_CAMEL_FULL.md`](GIT_ABLATION_CAMEL_FULL.md) ; relancer :
`python git_ablation_full.py --project camel`.

| Configuration | LR : AP (ΔAP, p) | ExtraTrees : AP (ΔAP, p) | Random Forest : AP (ΔAP, p) |
|---|---|---|---|
| C1 statiques | 0,371 | 0,424 | 0,379 |
| C2 + variations | 0,344 (−0,027 ; 0,21) | 0,447 (+0,023 ; 0,19) | 0,386 (+0,007 ; 0,78) |
| **C3 + Git** | **0,421 (+0,050 ; 0,010)** | **0,499 (+0,075 ; 0,002)** | **0,471 (+0,092 ; 0,001)** |
| C4 + variations + Git | 0,364 (−0,007 ; 0,81) | 0,441 (+0,017 ; 0,49) | 0,412 (+0,033 ; 0,25) |
| C5 = C3 + défauts antérieurs + ownership | 0,409 (+0,038 ; 0,085) | 0,469 (+0,045 ; 0,024) | 0,456 (+0,077 ; 0,002) |

- **Le gain de Git se confirme** : +0,050 à +0,092 d'AP (p ≤ 0,01) avec les trois classifieurs.
- **L'activité est de nouveau une famille utile** (+0,031 à +0,070, p ≤ 0,024). Sur Camel, les développeurs (LR, RF)
  et la **co-modification** (ExtraTrees +0,050, RF +0,079, p < 0,001) aident aussi. La co-modification donne le
  seul gain significatif de rappel à 20 % des LOC de toute l'étude Git (ExtraTrees : +0,032, p = 0,03).
- **Différences avec Ant** : les variations entre versions n'aident pas sur Camel, et les ajouter à Git (C4) annule
  une partie du gain. Les défauts antérieurs n'apportent rien sur Camel.
- **Conclusion sur deux projets** : les variables Git, surtout l'activité, améliorent nettement la détection ; leur
  effet sous budget reste faible. La meilleure combinaison dépend du projet (C4 sur Ant, C3 sur Camel), d'où
  l'intérêt d'une fusion qui pondère les sources classe par classe (étape 4).

## Ce qu'il faut faire ensuite

- Confirmer sur un second projet : cloner Apache Camel et relancer les deux scripts (seuls les tags changent).
- Garder **C4 (statiques + variations + Git)** comme entrée commune pour la suite : Rhazi enrichi, STAR enrichi et
  meilleurs arbres seront comparés avec ces mêmes entrées (fiche §4.6).
- Pour la priorisation sous budget, le levier reste le tri par densité de risque ; les variables Git améliorent
  l'ordre des classes, pas encore le nombre de défauts trouvés à 20 % des LOC.

# Retour du 17/12/2026 : tâches A à D (validation uniquement)

Généré par `python etape6.py report`. Aucune version de test n'a été lue (tests/test_etape6_leakage.py). Règles de choix fixées avant calcul (commit 5a1152a). Les valeurs sont celles des plis de validation au réglage choisi : elles servent à comparer les variantes entre elles, pas à annoncer une performance.

## Tâche A : réglage sur plusieurs versions

Plis : ant : 1.3–1.4 → 1.5 ; 1.3–1.5 → 1.6 | camel : 1.0 → 1.2 ; 1.0–1.2 → 1.4. Chaque pli entraîne sur toutes les versions antérieures. « Multi » : réglage sur l'AP moyenne des deux plis ; « une version » : réglage sur le dernier pli seul (ancien protocole). Toutes les classes ; ordre d'inspection p / LOC.

### ant

| Modèle | Réglage | Paramètre | AP 1.5 | AP 1.6 | AP moy. | R@20 moy. | Popt moy. | AP strict moy. |
|---|---|---|---|---|---|---|---|---|
| LR20 | multi | 0.01 | 0,397 | 0,611 | **0,504** | 0,276 | 0,640 | 0,587 |
| LR20 | une version | 0.003 | 0,378 | 0,619 | **0,499** | 0,292 | 0,631 | 0,574 |
| LR3 | multi | 0.003 | 0,339 | 0,576 | **0,457** | 0,271 | 0,643 | 0,549 |
| LR3 | une version | 0.003 | 0,339 | 0,576 | **0,457** | 0,271 | 0,643 | 0,549 |
| ET3 | multi | 10 | 0,319 | 0,636 | **0,478** | 0,287 | 0,644 | 0,552 |
| ET3 | une version | 10 | 0,319 | 0,636 | **0,478** | 0,287 | 0,644 | 0,552 |
| LGBM3 | multi | (15, 40, 100) | 0,255 | 0,632 | **0,443** | 0,278 | 0,652 | 0,533 |
| LGBM3 | une version | (15, 40, 100) | 0,255 | 0,632 | **0,443** | 0,278 | 0,652 | 0,533 |
| Fusion | multi | ép. 10, λ1 0.3, λ2 0.05 | 0,372 | 0,599 | **0,486** | 0,287 | 0,631 | 0,566 |
| Fusion | une version | ép. 40, λ1 0.3, λ2 0.05 | 0,328 | 0,608 | **0,468** | 0,292 | 0,635 | 0,550 |
| TabPFN3 | multi |  | 0,209 | 0,622 | **0,416** | 0,278 | 0,640 | 0,518 |

### camel

| Modèle | Réglage | Paramètre | AP 1.2 | AP 1.4 | AP moy. | R@20 moy. | Popt moy. | AP strict moy. |
|---|---|---|---|---|---|---|---|---|
| LR20 | multi | 0.01 | 0,489 | 0,379 | **0,434** | 0,517 | 0,768 | 0,528 |
| LR20 | une version | 0.01 | 0,489 | 0,379 | **0,434** | 0,517 | 0,768 | 0,528 |
| LR3 | multi | 0.003 | 0,566 | 0,422 | **0,494** | 0,549 | 0,792 | 0,482 |
| LR3 | une version | 0.003 | 0,566 | 0,422 | **0,494** | 0,549 | 0,792 | 0,482 |
| ET3 | multi | 5 | 0,513 | 0,478 | **0,496** | 0,513 | 0,760 | 0,637 |
| ET3 | une version | 5 | 0,513 | 0,478 | **0,496** | 0,513 | 0,760 | 0,637 |
| LGBM3 | multi | (7, 10, 100) | 0,487 | 0,431 | **0,459** | 0,454 | 0,750 | 0,544 |
| LGBM3 | une version | (7, 10, 100) | 0,487 | 0,431 | **0,459** | 0,454 | 0,750 | 0,544 |
| Fusion | multi | ép. 20, λ1 0.1, λ2 0.0 | 0,537 | 0,431 | **0,484** | 0,548 | 0,782 | 0,543 |
| Fusion | une version | ép. 70, λ1 0.1, λ2 0.1 | 0,523 | 0,429 | **0,476** | 0,528 | 0,767 | 0,543 |
| TabPFN3 | multi |  | 0,437 | 0,466 | **0,452** | 0,454 | 0,726 | 0,629 |

### Fenêtres strictes : une version ou toutes les versions antérieures

LR et ET sur 20 métriques + variations (entrées du tableau RQ2), évalués sur les classes de la fenêtre stricte (présentes dans les deux versions précédentes). « Une version » n'existe que lorsque la version précédente a elle-même une fenêtre stricte (Ant 1.5 → 1.6).

| Projet | Modèle | Entraînement | Plis | AP | R@20 | Popt |
|---|---|---|---|---|---|---|
| ant | LR | toutes antérieures | 1.5, 1.6 | 0,547 | 0,283 | 0,632 |
| ant | ET | toutes antérieures | 1.5, 1.6 | 0,601 | 0,292 | 0,648 |
| ant | LR | une version | 1.6 | 0,727 | 0,317 | 0,703 |
| ant | ET | une version | 1.6 | 0,700 | 0,317 | 0,644 |
| camel | LR | toutes antérieures | 1.4 | 0,438 | 0,421 | 0,723 |
| camel | ET | toutes antérieures | 1.4 | 0,514 | 0,491 | 0,765 |

## Tâche B : Rhazi et al. sur toutes les classes

Rhazi 20 métriques (D = 64) et Rhazi enrichi (mêmes entrées que ET3 sans les variations entre versions ; D = 16). N et époques réglés sur l'AP moyenne des plis ; mêmes plis et mêmes classes que la tâche A.

| Projet | Modèle | Réglage | AP moy. | R@20 moy. | Popt moy. |
|---|---|---|---|---|---|
| ant | Rhazi20 (20 var.) | N = 51, 200 ép. | 0,434 | 0,299 | 0,665 |
| ant | RhaziEnr (57 var.) | N = 71, 5 ép. | 0,425 | 0,229 | 0,646 |
| ant | LR20 (tâche A) | multi | 0,504 | 0,276 | 0,640 |
| ant | LR3 (tâche A) | multi | 0,457 | 0,271 | 0,643 |
| ant | ET3 (tâche A) | multi | 0,478 | 0,287 | 0,644 |
| camel | Rhazi20 (20 var.) | N = 71, 5 ép. | 0,368 | 0,417 | 0,644 |
| camel | RhaziEnr (57 var.) | N = 41, 5 ép. | 0,431 | 0,356 | 0,592 |
| camel | LR20 (tâche A) | multi | 0,434 | 0,517 | 0,768 |
| camel | LR3 (tâche A) | multi | 0,494 | 0,549 | 0,792 |
| camel | ET3 (tâche A) | multi | 0,496 | 0,513 | 0,760 |

### Découpage aléatoire (protocole de Rhazi et al.) contre découpage chronologique

Même version évaluée : la dernière version de validation (Ant 1.6, celle de l'article ; Camel 1.4). 20 métriques, toutes les classes. Aléatoire : 80/20 stratifié dans la version (proportion non donnée dans l'article), 9 graines de l'article, réglage sur une retenue stratifiée de 25 % des 80 %, moyenne ± écart-type. Chronologique : entraînement sur toutes les versions antérieures, réglage sur le pli précédent seulement, version entière évaluée. F1 pondéré au seuil 0,5.

| Projet | Modèle | Découpage | AP | F1 pondéré | R@20 | Popt |
|---|---|---|---|---|---|---|
| ant 1.6 | Rhazi | aléatoire | 0,568 ± 0,076 | 0,764 ± 0,045 | 0,316 | 0,684 |
| ant 1.6 | Rhazi | chronologique | 0,574 | 0,733 | 0,250 | 0,656 |
| ant 1.6 | LR | aléatoire | 0,652 ± 0,058 | 0,801 ± 0,055 | 0,287 | 0,689 |
| ant 1.6 | LR | chronologique | 0,611 | 0,770 | 0,272 | 0,664 |
| camel 1.4 | Rhazi | aléatoire | 0,285 ± 0,044 | 0,695 ± 0,025 | 0,410 | 0,679 |
| camel 1.4 | Rhazi | chronologique | 0,280 | 0,667 | 0,455 | 0,713 |
| camel 1.4 | LR | aléatoire | 0,368 ± 0,058 | 0,729 ± 0,025 | 0,479 | 0,746 |
| camel 1.4 | LR | chronologique | 0,379 | 0,699 | 0,455 | 0,726 |

## Tâche C : modèle tabulaire supplémentaire et exposant γ

LightGBM (LGBM3) sur les entrées de ET3, réglé comme les autres (grille de 18 réglages) ; TabPFN : voir la ligne TabPFN3 si les scores Colab ont été importés. γ choisi par modèle sur le Popt moyen des plis.

### ant : Popt (R@20) moyen selon γ

| Modèle | 0 | 0,25 | 0,5 | 0,75 | 1 | 1,25 | 1,5 | γ choisi |
|---|---|---|---|---|---|---|---|---|
| LR20 | 0,514 (0,190) | 0,612 (0,271) | 0,652 (0,261) | 0,643 (0,276) | 0,640 (0,276) | 0,637 (0,292) | 0,634 (0,298) | **0,5** |
| LR3 | 0,540 (0,191) | 0,607 (0,235) | 0,645 (0,261) | 0,646 (0,287) | 0,643 (0,271) | 0,639 (0,276) | 0,636 (0,276) | **0,75** |
| ET3 | 0,541 (0,170) | 0,605 (0,234) | 0,652 (0,283) | 0,649 (0,288) | 0,644 (0,287) | 0,641 (0,282) | 0,639 (0,282) | **0,5** |
| LGBM3 | 0,536 (0,164) | 0,579 (0,197) | 0,615 (0,219) | 0,638 (0,272) | 0,652 (0,278) | 0,662 (0,294) | 0,660 (0,320) | **1,25** |
| Fusion | 0,516 (0,185) | 0,629 (0,261) | 0,638 (0,281) | 0,634 (0,271) | 0,631 (0,287) | 0,630 (0,287) | 0,628 (0,287) | **0,5** |
| TabPFN3 | 0,543 (0,170) | 0,575 (0,223) | 0,601 (0,240) | 0,626 (0,251) | 0,640 (0,278) | 0,647 (0,251) | 0,646 (0,256) | **1,25** |

### camel : Popt (R@20) moyen selon γ

| Modèle | 0 | 0,25 | 0,5 | 0,75 | 1 | 1,25 | 1,5 | γ choisi |
|---|---|---|---|---|---|---|---|---|
| LR20 | 0,378 (0,138) | 0,602 (0,347) | 0,717 (0,449) | 0,758 (0,500) | 0,768 (0,517) | 0,770 (0,520) | 0,770 (0,526) | **1,5** |
| LR3 | 0,482 (0,174) | 0,674 (0,383) | 0,756 (0,491) | 0,784 (0,536) | 0,792 (0,549) | 0,792 (0,554) | 0,790 (0,561) | **1** |
| ET3 | 0,475 (0,192) | 0,626 (0,355) | 0,685 (0,433) | 0,729 (0,466) | 0,760 (0,513) | 0,778 (0,533) | 0,784 (0,540) | **1,5** |
| LGBM3 | 0,489 (0,227) | 0,630 (0,335) | 0,693 (0,372) | 0,729 (0,415) | 0,750 (0,454) | 0,763 (0,473) | 0,772 (0,524) | **1,5** |
| Fusion | 0,455 (0,157) | 0,652 (0,373) | 0,738 (0,484) | 0,773 (0,543) | 0,782 (0,548) | 0,783 (0,558) | 0,783 (0,556) | **1,25** |
| TabPFN3 | 0,483 (0,188) | 0,616 (0,351) | 0,669 (0,409) | 0,701 (0,433) | 0,726 (0,454) | 0,744 (0,484) | 0,756 (0,501) | **1,5** |

## Tâche D : label de la version précédente et activité récente

Ajouts à la vue évolutive des entrées R0, un groupe à la fois. prev_bug = label de la classe dans la version précédente ; act30 / act90 = commits et lignes modifiées dans les 30 / 90 jours avant la sortie. Moyenne des plis, écart à la base entre parenthèses. Fusion : réglage allégé (cfg et hp de la tâche A, époques re-choisies).

### ant

| Variante | LR3 AP / R@20 / Popt | ET3 AP / R@20 / Popt | LGBM3 AP / R@20 / Popt | Fusion AP / R@20 / Popt |
|---|---|---|---|---|
| base | 0,457 / 0,271 / 0,643 | 0,478 / 0,287 / 0,644 | 0,443 / 0,278 / 0,652 | 0,486 / 0,287 / 0,631 |
| +prev_bug | 0,458 (+0,001) / 0,271 (+0,000) / 0,643 (+0,000) | 0,479 (+0,001) / 0,287 (+0,000) / 0,644 (-0,001) | 0,446 (+0,003) / 0,289 (+0,011) / 0,653 (+0,001) | 0,458 (-0,028) / 0,287 (+0,000) / 0,633 (+0,001) |
| +act30 | 0,464 (+0,007) / 0,271 (+0,000) / 0,644 (+0,002) | 0,452 (-0,026) / 0,287 (+0,000) / 0,644 (+0,000) | 0,443 (-0,000) / 0,278 (+0,000) / 0,659 (+0,007) | 0,513 (+0,027) / 0,281 (-0,005) / 0,634 (+0,002) |
| +act90 | 0,462 (+0,004) / 0,271 (+0,000) / 0,645 (+0,002) | 0,463 (-0,015) / 0,287 (+0,000) / 0,645 (+0,000) | 0,404 (-0,039) / 0,289 (+0,011) / 0,659 (+0,007) | 0,513 (+0,027) / 0,281 (-0,005) / 0,633 (+0,002) |
| +all | 0,468 (+0,010) / 0,271 (+0,000) / 0,646 (+0,003) | 0,418 (-0,060) / 0,308 (+0,021) / 0,643 (-0,001) | 0,401 (-0,043) / 0,299 (+0,021) / 0,662 (+0,010) | 0,467 (-0,019) / 0,281 (-0,005) / 0,634 (+0,003) |

### camel

| Variante | LR3 AP / R@20 / Popt | ET3 AP / R@20 / Popt | LGBM3 AP / R@20 / Popt | Fusion AP / R@20 / Popt |
|---|---|---|---|---|
| base | 0,494 / 0,549 / 0,792 | 0,496 / 0,513 / 0,760 | 0,459 / 0,454 / 0,750 | 0,484 / 0,548 / 0,782 |
| +prev_bug | 0,534 (+0,040) / 0,563 (+0,014) / 0,799 (+0,007) | 0,525 (+0,030) / 0,536 (+0,023) / 0,786 (+0,025) | 0,460 (+0,001) / 0,437 (-0,017) / 0,724 (-0,026) | 0,522 (+0,038) / 0,565 (+0,017) / 0,798 (+0,016) |
| +act30 | 0,498 (+0,004) / 0,556 (+0,007) / 0,793 (+0,001) | 0,506 (+0,010) / 0,536 (+0,023) / 0,784 (+0,023) | 0,458 (-0,001) / 0,432 (-0,022) / 0,720 (-0,030) | 0,488 (+0,004) / 0,549 (+0,001) / 0,784 (+0,002) |
| +act90 | 0,496 (+0,002) / 0,554 (+0,005) / 0,792 (-0,000) | 0,495 (-0,001) / 0,509 (-0,005) / 0,759 (-0,001) | 0,442 (-0,017) / 0,461 (+0,007) / 0,759 (+0,009) | 0,485 (+0,001) / 0,549 (+0,001) / 0,784 (+0,002) |
| +all | 0,538 (+0,044) / 0,564 (+0,015) / 0,799 (+0,007) | 0,521 (+0,026) / 0,532 (+0,019) / 0,779 (+0,019) | 0,462 (+0,003) / 0,442 (-0,013) / 0,725 (-0,025) | 0,523 (+0,039) / 0,554 (+0,006) / 0,799 (+0,017) |


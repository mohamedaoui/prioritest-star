# Point 4 : test de faisabilité (décalage Git → gain de Git)

Règles pré-enregistrées dans `faisabilite.py` (commit `4e6ef2a`, avant toute exécution). ET3 et ET20 non réglés (ExtraTrees, min_samples_leaf = 5, 3 graines) ; entraînement sur A et toutes les versions antérieures, prédiction de toutes les classes de B.

## Conclusion

**Arrêt (pas de « go »).** Le décalage des variables Git mesuré sans label ne prévoit pas le gain de Git : Spearman(gain AP, AUC de domaine) = +0,185 (IC 95 % bootstrap projets [-0,365 ; +0,606]), de signe opposé à celui attendu, et POI 2.5→3.0 n'est pas parmi les 5 paires les plus décalées.

| Critère | Résultat |
|---|---|
| ρ ≤ −0,4 | non (ρ = +0,185) |
| IC 95 % exclut 0 | non |
| POI 2.5→3.0 parmi les 5 plus décalées | non (poi 1.5->2.0, xalan 2.6->2.7, xalan 2.4->2.5, xalan 2.5->2.6, xerces 1.1->1.2) |
| Signe négatif quel que soit le projet retiré | non |

## Corrélations de Spearman avec le gain

| Analyse | Gain AP | Gain R@20 |
|---|---|---|
| 22 paires, AUC de domaine | +0,185 [-0,365 ; +0,606] | +0,273 [-0,120 ; +0,793] |
| sans Xalan ni Log4j (17 paires) | +0,316 [-0,263 ; +0,688] | +0,305 [-0,227 ; +0,881] |
| KS moyen (descriptif) | -0,021 | -0,192 |
| KS max (descriptif) | -0,031 | -0,069 |
| log commits/jour B/A (descriptif) | -0,293 | -0,399 |
| part de B avec historique Git (descriptif) | -0,037 | -0,109 |

Retrait d'un projet (gain AP) : ant +0,123, camel +0,235, xalan +0,370, xerces +0,142, poi -0,032, synapse +0,227, velocity +0,269, log4j +0,149.

Limite : l'AUC de domaine est presque saturée (0,78 à 1,00, 20 paires sur 22 au-dessus de 0,90) : les variables de taux dépendent de la durée de la fenêtre de chaque version, donc A et B se séparent presque toujours. La mesure distingue mal les paires.

## Table des paires

| Projet | Paire | n(B) | AP ET3 | AP ET20 | Gain AP | Gain R@20 | AUC domaine | KS moy | KS max | log c/j B/A | part Git B |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ant | 1.3->1.4 | 178 | 0,267 | 0,294 | -0,028 | +0,050 | 0,961 | 0,395 | 0,708 | +0,158 | 0,994 |
| ant | 1.4->1.5 | 293 | 0,229 | 0,323 | -0,094 | -0,062 | 0,951 | 0,456 | 0,538 | +0,987 | 0,986 |
| ant | 1.5->1.6 | 351 | 0,636 | 0,594 | +0,042 | +0,043 | 0,953 | 0,310 | 0,428 | -0,540 | 0,997 |
| ant | 1.6->1.7 | 745 | 0,616 | 0,562 | +0,054 | +0,072 | 0,977 | 0,290 | 0,443 | -0,288 | 0,995 |
| camel | 1.0->1.2 | 608 | 0,511 | 0,461 | +0,050 | +0,093 | 0,989 | 0,338 | 0,598 | -0,327 | 0,979 |
| camel | 1.2->1.4 | 872 | 0,479 | 0,428 | +0,051 | +0,034 | 0,978 | 0,275 | 0,391 | -0,238 | 0,970 |
| camel | 1.4->1.6 | 965 | 0,520 | 0,420 | +0,100 | -0,011 | 0,934 | 0,321 | 0,365 | -0,256 | 0,967 |
| xalan | 2.4->2.5 | 803 | 0,623 | 0,619 | +0,005 | +0,026 | 0,999 | 0,536 | 0,604 | -0,426 | 0,928 |
| xalan | 2.5->2.6 | 885 | 0,734 | 0,756 | -0,022 | +0,000 | 0,998 | 0,460 | 0,724 | +0,444 | 0,982 |
| xalan | 2.6->2.7 | 909 | 1,000 | 0,999 | +0,001 | +0,030 | 0,999 | 0,602 | 0,783 | -1,050 | 0,985 |
| xerces | 1.1->1.2 | 440 | 0,403 | 0,354 | +0,050 | +0,000 | 0,990 | 0,534 | 0,870 | +0,603 | 0,720 |
| xerces | 1.2->1.3 | 453 | 0,199 | 0,199 | +0,000 | +0,000 | 0,775 | 0,136 | 0,212 | -0,678 | 0,728 |
| xerces | 1.3->1.4.4 | 588 | 0,736 | 0,698 | +0,038 | +0,094 | 0,786 | 0,153 | 0,255 | -1,350 | 0,354 |
| poi | 1.5->2.0 | 314 | 0,174 | 0,114 | +0,060 | +0,054 | 1,000 | 0,526 | 0,799 | -0,854 | 0,984 |
| poi | 2.0->2.5 | 385 | 0,621 | 0,788 | -0,167 | -0,141 | 0,906 | 0,461 | 0,560 | -1,338 | 0,987 |
| poi | 2.5->3.0 | 442 | 0,794 | 0,813 | -0,019 | +0,000 | 0,949 | 0,468 | 0,532 | +0,603 | 0,986 |
| synapse | 1.0->1.1 | 222 | 0,463 | 0,542 | -0,079 | -0,083 | 0,978 | 0,399 | 0,602 | +0,615 | 1,000 |
| synapse | 1.1->1.2 | 256 | 0,579 | 0,572 | +0,007 | +0,070 | 0,961 | 0,145 | 0,243 | -0,125 | 1,000 |
| velocity | 1.4->1.5 | 214 | 0,768 | 0,636 | +0,133 | +0,000 | 0,958 | 0,263 | 0,443 | -0,257 | 1,000 |
| velocity | 1.5->1.6 | 229 | 0,644 | 0,516 | +0,128 | +0,026 | 0,956 | 0,641 | 0,703 | -0,472 | 1,000 |
| log4j | 1.0->1.1 | 109 | 0,874 | 0,816 | +0,057 | +0,054 | 0,979 | 0,491 | 0,673 | -0,827 | 0,743 |
| log4j | 1.1->1.2 | 205 | 0,968 | 0,964 | +0,004 | +0,016 | 0,903 | 0,248 | 0,335 | -0,159 | 0,829 |

Figures : `results/faisabilite/scatter_ap.png`, `results/faisabilite/scatter_r20.png`.

# Test de faisabilité v2 : gains par source et règle prudente (22 paires)

Règles commitées avant exécution (`faisabilite_v2.py`). Gain d'une source = métrique de la moyenne des rangs LR + ET sur les 20 métriques + cette source, moins la LR sur les 20 métriques (réglages de la configuration figée, ET à 5 graines).

## Règle prudente (historique = paires antérieures du même projet)

| | AP moyenne | R@20 moyen |
|---|---|---|
| Règle prudente | 0,583 | 0,524 |
| LR 20 métriques | 0,577 | 0,523 |
| ET3 | 0,593 | 0,526 |

| Écart de la règle | AP : écart [IC 95 %], paires > 0 | R@20 : écart [IC 95 %], paires > 0 |
|---|---|---|
| contre LR20 | +0,006 [+0,002 ; +0,010], 4/22 | +0,001 [-0,004 ; +0,004], 3/22 |
| contre ET3 | -0,010 [-0,023 ; +0,004], 11/22 | -0,002 [-0,015 ; +0,007], 7/22 |

Variante de sensibilité (historique = toutes les paires déjà étiquetées, tous projets) : AP 0,580, R@20 0,519 ; écart d'AP avec LR20 +0,003, de R@20 -0,004.

**Critère fixé d'avance : continuer** (écart d'AP avec LR20 +0,006, écart de R@20 +0,001).

**Conclusion en une phrase :** la règle prudente passe le critère fixé d'avance de justesse (AP +0,006 et R@20 +0,001 face à la LR), mais elle ne retient une source que dans 5 paires sur 22 et reste sous ET3 en AP (−0,010) : le gain est réel mais très petit.

**Correction à signaler :** une première exécution donnait « arrêter » (R@20 −0,019). La cause était une erreur d'implémentation, pas la règle : sans source retenue, la règle renvoyait les *rangs* de LR20 au lieu de ses probabilités, et l'ordre « score / LOC » des rangs n'est pas celui des probabilités. Corrigé dans un commit séparé avant de relancer, règles inchangées ; les résultats d'avant correction sont gardés dans `results/faisabilite_v2/*_avant_correction.*`. Le même effet touche le modèle final figé (moyenne des rangs, puis tri par rang / LOC), ce qui explique en partie son R@20 et son Popt plus bas que ceux de la LR au run final.

## Gains par source et par paire (AP / R@20), sources retenues par la règle

| Projet | Paire | LR20 AP | VER | GIT | GRA | Retenues (poids) | KS moy | log activité B/A |
|---|---|---|---|---|---|---|---|---|
| ant | 1.3->1.4 | 0,285 | +0,005 / +0,000 | +0,009 / +0,025 | -0,009 / +0,000 | — | 0,332 | -0,314 |
| ant | 1.4->1.5 | 0,397 | -0,036 / +0,000 | +0,003 / -0,062 | -0,011 / -0,031 | — | 0,296 | +0,298 |
| ant | 1.5->1.6 | 0,611 | +0,007 / +0,000 | +0,031 / +0,000 | -0,006 / -0,011 | — | 0,183 | -0,022 |
| ant | 1.6->1.7 | 0,597 | +0,046 / +0,030 | +0,029 / +0,030 | -0,005 / +0,006 | — | 0,261 | -0,084 |
| camel | 1.0->1.2 | 0,489 | -0,011 / -0,065 | +0,055 / +0,005 | +0,016 / -0,042 | — | 0,321 | -0,230 |
| camel | 1.2->1.4 | 0,379 | +0,124 / +0,048 | +0,047 / +0,048 | +0,089 / +0,076 | GIT (2,676) | 0,267 | +0,010 |
| camel | 1.4->1.6 | 0,371 | +0,111 / +0,032 | +0,049 / +0,011 | +0,111 / +0,064 | GIT (3,0), GRA (3,0) | 0,293 | -0,456 |
| xalan | 2.4->2.5 | 0,626 | -0,010 / -0,016 | -0,016 / -0,005 | +0,001 / +0,005 | — | 0,497 | -0,636 |
| xalan | 2.5->2.6 | 0,760 | -0,044 / -0,015 | -0,051 / -0,041 | -0,009 / +0,005 | — | 0,629 | +0,717 |
| xalan | 2.6->2.7 | 0,998 | +0,001 / -0,016 | +0,002 / -0,028 | +0,001 / -0,030 | — | 0,646 | -0,566 |
| xerces | 1.1->1.2 | 0,190 | +0,030 / -0,014 | +0,064 / -0,014 | +0,147 / +0,000 | — | 0,615 | -1,007 |
| xerces | 1.2->1.3 | 0,229 | -0,005 / +0,029 | -0,029 / +0,014 | +0,046 / +0,043 | GRA (3,0) | 0,159 | +0,223 |
| xerces | 1.3->1.4.4 | 0,772 | +0,081 / -0,066 | -0,051 / -0,055 | -0,114 / -0,062 | GRA (3,0) | 0,174 | -1,158 |
| poi | 1.5->2.0 | 0,200 | -0,083 / -0,135 | -0,037 / -0,162 | -0,007 / -0,081 | — | 0,395 | -0,286 |
| poi | 2.0->2.5 | 0,808 | -0,127 / -0,044 | -0,153 / -0,141 | -0,129 / -0,089 | — | 0,343 | -0,535 |
| poi | 2.5->3.0 | 0,852 | -0,037 / -0,039 | +0,035 / -0,014 | -0,019 / -0,032 | — | 0,463 | +0,694 |
| synapse | 1.0->1.1 | 0,562 | +0,008 / +0,033 | -0,060 / -0,067 | -0,063 / +0,000 | — | 0,302 | -0,150 |
| synapse | 1.1->1.2 | 0,581 | +0,012 / +0,000 | +0,018 / -0,047 | +0,027 / +0,023 | — | 0,142 | -0,057 |
| velocity | 1.4->1.5 | 0,635 | +0,009 / -0,035 | +0,105 / -0,070 | +0,058 / -0,007 | — | 0,235 | +0,186 |
| velocity | 1.5->1.6 | 0,601 | +0,010 / -0,013 | +0,102 / +0,038 | -0,066 / -0,038 | — | 0,491 | -0,220 |
| log4j | 1.0->1.1 | 0,793 | +0,021 / +0,000 | +0,077 / +0,081 | +0,079 / +0,027 | — | 0,530 | -0,293 |
| log4j | 1.1->1.2 | 0,960 | +0,000 / -0,021 | +0,010 / -0,021 | +0,006 / -0,026 | GIT (2,558), GRA (2,341) | 0,236 | +0,412 |

| Gain moyen sur les 22 paires | VER | GIT | GRA |
|---|---|---|---|
| AP | +0,005 | +0,011 | +0,007 |
| R@20 | -0,014 | -0,022 | -0,009 |
| paires où le gain d'AP > 0 | 14/22 | 15/22 | 11/22 |

## Mesures sans labels (Spearman avec le gain d'AP de chaque source, descriptif)

| Mesure | VER | GIT | GRA |
|---|---|---|---|
| ks_moy | -0,321 | +0,020 | -0,099 |
| ks_max | -0,224 | +0,152 | +0,022 |
| log_rapport_activite | -0,270 | +0,091 | -0,008 |

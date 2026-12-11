# Étape 3c — graphe d'imports contre descripteurs simples (ant, test 1.7 : 292 classes, 102 défectueuses)

Généré par `python graph_test.py --project ant`. « reord » : arêtes permutées en conservant les degrés.

| Modèle | AP | R@20 % LOC | Popt |
|---|---|---|---|
| LR|sans | 0,799 | 0,304 | 0,713 |
| LR|desc | 0,779 | 0,304 | 0,708 |
| LR|desc_reord | 0,794 | 0,314 | 0,713 |
| ET|sans | 0,805 | 0,324 | 0,730 |
| ET|desc | 0,788 | 0,353 | 0,726 |
| ET|desc_reord | 0,802 | 0,343 | 0,730 |
| A2 | 0,808 | 0,314 | 0,718 |
| A3 | 0,797 | 0,294 | 0,717 |
| A3_reord | 0,802 | 0,304 | 0,721 |

| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |
|---|---|---|---|
| LR|desc vs LR|sans | -0,020 (0,050) | +0,000 (1,000) | -0,005 (0,186) |
| LR|desc vs LR|desc_reord | -0,015 (0,104) | -0,010 (1,000) | -0,005 (0,177) |
| ET|desc vs ET|sans | -0,017 (0,119) | +0,029 (1,000) | -0,004 (0,163) |
| ET|desc vs ET|desc_reord | -0,014 (0,079) | +0,010 (1,000) | -0,004 (0,134) |
| A3 vs A2 | -0,011 (0,091) | -0,020 (0,599) | -0,002 (0,735) |
| A3 vs A3_reord | -0,005 (0,257) | -0,010 (0,777) | -0,004 (0,366) |
| A3_reord vs A2 | -0,006 (0,258) | -0,010 (1,000) | +0,002 (0,429) |

# Étape 3c — graphe d'imports contre descripteurs simples (camel, test 1.6 : 565 classes, 127 défectueuses)

Généré par `python graph_test.py --project camel`. « reord » : arêtes permutées en conservant les degrés.

| Modèle | AP | R@20 % LOC | Popt |
|---|---|---|---|
| LR|sans | 0,438 | 0,535 | 0,782 |
| LR|desc | 0,466 | 0,583 | 0,804 |
| LR|desc_reord | 0,472 | 0,551 | 0,799 |
| ET|sans | 0,445 | 0,520 | 0,779 |
| ET|desc | 0,514 | 0,559 | 0,796 |
| ET|desc_reord | 0,469 | 0,528 | 0,783 |
| A2 | 0,507 | 0,567 | 0,810 |
| A3 | 0,533 | 0,528 | 0,796 |
| A3_reord | 0,499 | 0,512 | 0,777 |

| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |
|---|---|---|---|
| LR|desc vs LR|sans | +0,028 (0,333) | +0,047 (0,108) | +0,022 (0,202) |
| LR|desc vs LR|desc_reord | -0,006 (0,928) | +0,032 (0,146) | +0,005 (0,746) |
| ET|desc vs ET|sans | +0,069 (0,000) | +0,039 (0,014) | +0,017 (0,000) |
| ET|desc vs ET|desc_reord | +0,045 (0,026) | +0,032 (0,028) | +0,013 (0,000) |
| A3 vs A2 | +0,025 (0,302) | -0,039 (0,168) | -0,015 (0,394) |
| A3 vs A3_reord | +0,034 (0,167) | +0,016 (1,000) | +0,019 (0,268) |
| A3_reord vs A2 | -0,008 (0,665) | -0,055 (0,167) | -0,034 (0,004) |

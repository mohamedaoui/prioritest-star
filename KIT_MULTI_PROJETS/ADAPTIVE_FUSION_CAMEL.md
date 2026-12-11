# Étape 4 — fusion adaptative (camel, test 1.6 : 965 classes, 188 défectueuses ; 108 nouvelles, 164 isolées)

Meilleure variante sur la validation : **mean+BCE**. Généré par `python adaptive_fusion.py --project camel`.

| Modèle | AP | R@10 % | R@20 % | R@30 % | Popt | AP nouv. / anc. | AP isolées / connectées |
|---|---|---|---|---|---|---|---|
| concat+BCE | 0,412 | 0,415 | 0,543 | 0,681 | 0,805 | 0,316 / 0,424 | 0,018 / 0,429 |
| mean+BCE | 0,418 | 0,420 | 0,585 | 0,691 | 0,817 | 0,421 / 0,427 | 0,023 / 0,429 |
| gate+BCE | 0,404 | 0,420 | 0,580 | 0,649 | 0,792 | 0,326 / 0,417 | 0,013 / 0,413 |
| adapt+BCE | 0,415 | 0,426 | 0,580 | 0,670 | 0,793 | 0,258 / 0,431 | 0,014 / 0,424 |
| adapt+SupCon | 0,411 | 0,426 | 0,585 | 0,660 | 0,791 | 0,277 / 0,426 | 0,013 / 0,419 |
| adapt+SupCon+align_fixe | 0,411 | 0,426 | 0,585 | 0,660 | 0,791 | 0,277 / 0,426 | 0,013 / 0,419 |
| adapt+SupCon+align_pondere | 0,411 | 0,426 | 0,585 | 0,660 | 0,791 | 0,277 / 0,426 | 0,013 / 0,419 |
| LR (mêmes entrées) | 0,384 | 0,426 | 0,617 | 0,713 | 0,814 | 0,436 / 0,387 | 0,032 / 0,393 |
| ET (mêmes entrées) | 0,521 | 0,452 | 0,617 | 0,739 | 0,832 | 0,369 / 0,538 | 0,026 / 0,529 |
| RF (mêmes entrées) | 0,509 | 0,468 | 0,601 | 0,718 | 0,832 | 0,306 / 0,528 | 0,020 / 0,517 |

| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |
|---|---|---|---|
| mean+BCE vs concat+BCE | +0,006 (0,421) | +0,043 (0,222) | +0,012 (0,007) |
| gate+BCE vs concat+BCE | -0,007 (0,684) | +0,037 (0,375) | -0,013 (0,356) |
| adapt+BCE vs gate+BCE | +0,010 (0,118) | +0,000 (1,000) | +0,001 (0,411) |
| adapt+BCE vs mean+BCE | -0,003 (0,800) | -0,005 (1,000) | -0,024 (0,036) |
| adapt+SupCon vs adapt+BCE | -0,004 (0,458) | +0,005 (1,000) | -0,002 (0,023) |
| adapt+SupCon+align_fixe vs adapt+SupCon | +0,000 (1,000) | +0,000 (1,000) | +0,000 (1,000) |
| adapt+SupCon+align_pondere vs adapt+SupCon | +0,000 (1,000) | +0,000 (1,000) | +0,000 (1,000) |
| adapt+SupCon+align_pondere vs adapt+SupCon+align_fixe | +0,000 (1,000) | +0,000 (1,000) | +0,000 (1,000) |
| mean+BCE vs LR (mêmes entrées) | +0,035 (0,007) | -0,032 (0,127) | +0,003 (0,708) |
| mean+BCE vs ET (mêmes entrées) | -0,102 (0,000) | -0,032 (0,235) | -0,016 (0,079) |
| mean+BCE vs RF (mêmes entrées) | -0,091 (0,000) | -0,016 (0,594) | -0,015 (0,075) |

Robustesse (adapt+BCE, graine 100) : poids moyens (S, E, G) = [0.30399999022483826, 0.4480000138282776, 0.24699999392032623] ; AP sans la vue évolutive = 0,404, sans la vue relationnelle = 0,356.

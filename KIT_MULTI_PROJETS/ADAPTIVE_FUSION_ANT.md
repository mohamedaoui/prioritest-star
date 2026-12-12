# Étape 4 — fusion adaptative (ant, test 1.7 : 745 classes, 166 défectueuses ; 395 nouvelles, 92 isolées)

Meilleure variante sur la validation : **adapt+SupCon+align_pondere**. Généré par `python adaptive_fusion.py --project ant`.

| Modèle | AP | R@10 % | R@20 % | R@30 % | Popt | AP nouv. / anc. | AP isolées / connectées |
|---|---|---|---|---|---|---|---|
| concat+BCE | 0,631 | 0,157 | 0,259 | 0,392 | 0,620 | 0,301 / 0,782 | 0,374 / 0,654 |
| mean+BCE | 0,626 | 0,157 | 0,265 | 0,392 | 0,620 | 0,288 / 0,755 | 0,384 / 0,651 |
| gate+BCE | 0,631 | 0,157 | 0,265 | 0,386 | 0,619 | 0,296 / 0,778 | 0,379 / 0,654 |
| adapt+BCE | 0,634 | 0,157 | 0,265 | 0,386 | 0,621 | 0,297 / 0,776 | 0,390 / 0,657 |
| adapt+SupCon | 0,639 | 0,133 | 0,271 | 0,380 | 0,622 | 0,292 / 0,767 | 0,408 / 0,663 |
| adapt+SupCon+align_fixe | 0,639 | 0,133 | 0,271 | 0,380 | 0,622 | 0,292 / 0,767 | 0,408 / 0,663 |
| adapt+SupCon+align_pondere | 0,641 | 0,139 | 0,283 | 0,373 | 0,622 | 0,293 / 0,764 | 0,413 / 0,664 |
| LR (mêmes entrées) | 0,630 | 0,145 | 0,283 | 0,373 | 0,620 | 0,301 / 0,790 | 0,410 / 0,653 |
| ET (mêmes entrées) | 0,619 | 0,163 | 0,283 | 0,392 | 0,627 | 0,301 / 0,773 | 0,425 / 0,638 |
| RF (mêmes entrées) | 0,604 | 0,157 | 0,289 | 0,392 | 0,631 | 0,293 / 0,770 | 0,425 / 0,621 |

| Comparaison | ΔAP (p) | ΔR@20 (p) | ΔPopt (p) |
|---|---|---|---|
| mean+BCE vs concat+BCE | -0,006 (0,470) | +0,006 (0,673) | -0,001 (0,843) |
| gate+BCE vs concat+BCE | -0,001 (0,931) | +0,006 (0,872) | -0,001 (0,660) |
| adapt+BCE vs gate+BCE | +0,003 (0,356) | +0,000 (1,000) | +0,002 (0,035) |
| adapt+BCE vs mean+BCE | +0,009 (0,309) | +0,000 (1,000) | +0,002 (0,434) |
| adapt+SupCon vs adapt+BCE | +0,005 (0,435) | +0,006 (0,699) | +0,000 (0,879) |
| adapt+SupCon+align_fixe vs adapt+SupCon | +0,000 (1,000) | +0,000 (1,000) | +0,000 (1,000) |
| adapt+SupCon+align_pondere vs adapt+SupCon | +0,002 (0,435) | +0,012 (1,000) | +0,000 (0,610) |
| adapt+SupCon+align_pondere vs adapt+SupCon+align_fixe | +0,002 (0,435) | +0,012 (1,000) | +0,000 (0,610) |
| adapt+SupCon+align_pondere vs LR (mêmes entrées) | +0,011 (0,360) | +0,000 (1,000) | +0,002 (0,466) |
| adapt+SupCon+align_pondere vs ET (mêmes entrées) | +0,022 (0,269) | +0,000 (1,000) | -0,005 (0,132) |
| adapt+SupCon+align_pondere vs RF (mêmes entrées) | +0,037 (0,108) | -0,006 (0,655) | -0,009 (0,089) |

Robustesse (adapt+BCE, graine 100) : poids moyens (S, E, G) = [0.5960000157356262, 0.210999995470047, 0.19300000369548798] ; AP sans la vue évolutive = 0,591, sans la vue relationnelle = 0,631.

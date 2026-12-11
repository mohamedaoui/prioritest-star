# Étape 2 — Rhazi et al. reproduit sur ant (292 classes de test, 102 défectueuses)

Mêmes classes, même partition chronologique, même budget de réglage sur la validation. Scores : probabilité moyenne de 10 graines. Seuil de décision 0,5 (pour Rhazi, c'est exactement son vote pondéré). Généré par `python compare_rhazi.py --project ant`.

| Modèle | AP | Rappel@10 % LOC | Rappel@20 % LOC | Rappel@30 % LOC | Popt | F1 défectueuses | F1 pondéré | Accuracy |
|---|---|---|---|---|---|---|---|---|
| Régression logistique | 0,798 | 0,147 | 0,324 | 0,451 | 0,714 | 0,713 | 0,811 | 0,815 |
| Random Forest | 0,810 | 0,186 | 0,363 | 0,510 | 0,750 | 0,751 | 0,836 | 0,839 |
| ExtraTrees | 0,807 | 0,206 | 0,373 | 0,490 | 0,738 | 0,745 | 0,832 | 0,836 |
| Vote kNN cosinus (règle seule) | 0,789 | 0,137 | 0,294 | 0,461 | 0,710 | 0,621 | 0,774 | 0,791 |
| STAR A2 (TCN) | 0,802 | 0,167 | 0,284 | 0,471 | 0,709 | 0,730 | 0,814 | 0,815 |
| STAR A5 (recommandé) | 0,805 | 0,167 | 0,294 | 0,461 | 0,718 | 0,725 | 0,808 | 0,808 |
| Mélange STAR + LR + ET | 0,807 | 0,176 | 0,333 | 0,461 | 0,721 | 0,735 | 0,820 | 0,822 |
| Rhazi (20 métriques) | 0,828 | 0,176 | 0,363 | 0,529 | 0,755 | 0,747 | 0,828 | 0,829 |
| Rhazi (20 métriques + variations) | 0,800 | 0,157 | 0,314 | 0,471 | 0,724 | 0,727 | 0,821 | 0,825 |

**Écarts appariés contre Rhazi (20 métriques)** (bootstrap sur les classes) :

| Modèle | ΔAP | ΔRappel@20 % LOC | ΔPopt |
|---|---|---|---|
| Régression logistique | -0,029 [-0,066 ; +0,006], p = 0,118 | -0,039 [-0,132 ; +0,012], p = 0,146 | -0,042 [-0,081 ; -0,006], p = 0,027 |
| Random Forest | -0,018 [-0,055 ; +0,018], p = 0,371 | +0,000 [-0,091 ; +0,046], p = 0,602 | -0,005 [-0,042 ; +0,030], p = 0,694 |
| ExtraTrees | -0,020 [-0,061 ; +0,017], p = 0,372 | +0,010 [-0,083 ; +0,056], p = 0,716 | -0,017 [-0,053 ; +0,015], p = 0,282 |
| Vote kNN cosinus (règle seule) | -0,039 [-0,081 ; +0,001], p = 0,052 | -0,069 [-0,137 ; +0,000], p = 0,052 | -0,046 [-0,087 ; -0,007], p = 0,019 |
| STAR A2 (TCN) | -0,026 [-0,060 ; +0,010], p = 0,157 | -0,078 [-0,158 ; -0,019], p = 0,013 | -0,046 [-0,087 ; -0,012], p = 0,012 |
| STAR A5 (recommandé) | -0,023 [-0,056 ; +0,010], p = 0,190 | -0,069 [-0,141 ; -0,009], p = 0,037 | -0,038 [-0,076 ; -0,003], p = 0,039 |
| Mélange STAR + LR + ET | -0,020 [-0,056 ; +0,015], p = 0,276 | -0,029 [-0,120 ; +0,029], p = 0,288 | -0,034 [-0,072 ; +0,001], p = 0,059 |
| Rhazi (20 métriques + variations) | -0,027 [-0,064 ; +0,004], p = 0,092 | -0,049 [-0,112 ; +0,010], p = 0,126 | -0,031 [-0,065 ; -0,001], p = 0,043 |

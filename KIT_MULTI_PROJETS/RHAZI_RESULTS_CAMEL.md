# Étape 2 — Rhazi et al. reproduit sur camel (565 classes de test, 127 défectueuses)

Mêmes classes, même partition chronologique, même budget de réglage sur la validation. Scores : probabilité moyenne de 10 graines. Seuil de décision 0,5 (pour Rhazi, c'est exactement son vote pondéré). Généré par `python compare_rhazi.py --project camel`.

| Modèle | AP | Rappel@10 % LOC | Rappel@20 % LOC | Rappel@30 % LOC | Popt | F1 défectueuses | F1 pondéré | Accuracy |
|---|---|---|---|---|---|---|---|---|
| Régression logistique | 0,452 | 0,433 | 0,559 | 0,669 | 0,784 | 0,447 | 0,727 | 0,715 |
| Random Forest | 0,479 | 0,378 | 0,559 | 0,654 | 0,781 | 0,352 | 0,758 | 0,791 |
| ExtraTrees | 0,486 | 0,441 | 0,551 | 0,661 | 0,790 | 0,433 | 0,751 | 0,754 |
| STAR A2 (TCN) | 0,507 | 0,402 | 0,567 | 0,661 | 0,810 | 0,464 | 0,769 | 0,775 |
| STAR A5 (recommandé) | 0,539 | 0,417 | 0,520 | 0,669 | 0,814 | 0,494 | 0,785 | 0,793 |
| Mélange STAR + LR + ET | 0,517 | 0,441 | 0,559 | 0,677 | 0,803 | 0,473 | 0,769 | 0,772 |
| Rhazi (20 métriques) | 0,440 | 0,417 | 0,551 | 0,630 | 0,778 | 0,390 | 0,728 | 0,729 |
| Rhazi (20 métriques + variations) | 0,374 | 0,417 | 0,543 | 0,630 | 0,771 | 0,385 | 0,693 | 0,678 |

**Écarts appariés contre Rhazi (20 métriques)** (bootstrap sur les classes) :

| Modèle | ΔAP | ΔRappel@20 % LOC | ΔPopt |
|---|---|---|---|
| Régression logistique | +0,011 [-0,043 ; +0,068], p = 0,703 | +0,008 [-0,045 ; +0,051], p = 1,000 | +0,005 [-0,011 ; +0,022], p = 0,503 |
| Random Forest | +0,038 [-0,021 ; +0,095], p = 0,200 | +0,008 [-0,052 ; +0,076], p = 0,765 | +0,003 [-0,023 ; +0,028], p = 0,803 |
| ExtraTrees | +0,046 [-0,005 ; +0,093], p = 0,079 | +0,000 [-0,061 ; +0,057], p = 1,000 | +0,012 [-0,006 ; +0,029], p = 0,170 |
| STAR A2 (TCN) | +0,067 [+0,008 ; +0,128], p = 0,022 | +0,016 [-0,051 ; +0,080], p = 0,743 | +0,032 [+0,002 ; +0,062], p = 0,035 |
| STAR A5 (recommandé) | +0,098 [+0,036 ; +0,162], p = 0,001 | -0,032 [-0,095 ; +0,055], p = 0,662 | +0,036 [+0,004 ; +0,066], p = 0,025 |
| Mélange STAR + LR + ET | +0,077 [+0,020 ; +0,136], p = 0,004 | +0,008 [-0,042 ; +0,065], p = 0,778 | +0,025 [+0,009 ; +0,042], p = 0,006 |
| Rhazi (20 métriques + variations) | -0,066 [-0,123 ; -0,011], p = 0,025 | -0,008 [-0,063 ; +0,052], p = 0,987 | -0,008 [-0,029 ; +0,012], p = 0,462 |

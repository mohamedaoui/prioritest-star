# Le TCN comme variable du classifieur « bug ou non » (Ant) — 05/12/2026

Script : `classic_ml/tcn_features.py` ; sorties : `results/classic_ml_tcn/ant/` (`run.log`, `final_metrics.json`,
`model_*.joblib`, poids du TCN `tcn_random.pt` / `tcn_temporal.pt`). Les modèles de `results/classic_ml*/` ne sont pas modifiés.

```bash
python classic_ml/tcn_features.py --project ant --time-limit-min 40 --trials 80 --temporal-trials 40
```

## Méthode
- **TCN** = la branche temporelle de STAR (`src/model.py`) : Conv1D causale, noyau 2, dilatations 1 et 2, sur les
  20 métriques (log) de la classe aux versions v-2, v-1, v, plus leurs variations et un indicateur de présence, puis zT (32).
  Il est entraîné à prédire « bug ou non » (BCE pondérée), moyenne de 5 graines.
- Sa sortie devient **une variable, `tcn_score`**. Sur la partie entraînement, elle est calculée **hors pli** (5 plis) :
  le classifieur ne voit jamais un score calculé à partir de sa propre étiquette. Sur le test, elle vient des TCN
  entraînés sur toute la partie entraînement. Réglage du TCN (époques, weight decay) sur l'entraînement seulement.
- Remarque : un entraînement long surapprend (300 époques : AUC hors pli 0,68) ; retenu : 20 époques (AUC 0,76).
- Comparaison à budget égal : jeux `history`, `history+tcn`, `process`, `process+tcn` ; LR / XGBoost / LightGBM ×
  (aucun, poids de classes), 80 essais Optuna par étude, CV 10 plis, seuil hors pli ; un seul passage sur le test.

## Résultats
| Test | Variables | Modèle | Accuracy | F1 bug | AUC |
|---|---|---|---|---|---|
| Aléatoire 20 % | TCN seul | TCN | 0,837 | 0,581 | 0,845 |
| Aléatoire 20 % | historique | LightGBM | 0,840 | 0,556 | 0,839 |
| Aléatoire 20 % | historique + TCN | XGBoost | 0,847 | 0,574 | 0,842 |
| Aléatoire 20 % | historique + git | XGBoost | 0,850 | 0,579 | 0,858 |
| Aléatoire 20 % | **historique + git + TCN** | XGBoost | **0,860** | **0,618** | **0,861** |
| Temporel 1.3–1.6 → 1.7 | TCN seul | TCN | 0,808 | 0,500 | 0,797 |
| Temporel | historique + git | XGBoost | 0,776 | 0,269 | 0,811 |
| Temporel | historique + git + TCN | XGBoost | 0,805 | 0,472 | 0,823 |

- `tcn_score` est la **3e / 4e variable la plus importante** (SHAP), après rfc, loc et commits.
- Gain sur le test aléatoire : +1,0 point (5 classes corrigées, 2 perdues sur 300). **Non significatif** :
  McNemar p = 0,45 ; IC bootstrap 95 % du gain [−0,7 ; +2,7] points.
- Test temporel : l'AUC monte (0,811 → 0,823) ; l'accuracy de `process` seul souffre ici du seuil trop strict déjà
  observé (corrigé par `temporal_threshold.py`, 0,814), donc le +2,9 points d'accuracy n'est pas un gain propre du TCN.
- Le TCN **seul** (sans aucune autre variable) fait aussi bien que la régression logistique sur les 20 métriques (0,837 contre 0,833).

**Conclusion :** le TCN apporte une information utile et donne la meilleure accuracy obtenue (86,0 %), mais le gain par
rapport à historique + git reste dans la marge d'erreur d'un test de 300 classes.

# Classifieurs classiques sur les CSV PROMISE bruts (Ant) — objectif 89 % d'accuracy

Exécution v2 (recherche maximale) le 04/12/2026, 81 min, 9 cœurs CPU + RTX 3080 pour le MLP :

```bash
python classic_ml/train_classic.py --project ant --time-limit-min 120 --trials 100
```

Sorties : `results/classic_ml/ant/` :
- `model_base.joblib` et `model_history.joblib` : test aléatoire ;
- `model_temporal_base.joblib` et `model_temporal_history.joblib` : test temporel ;
- `trials.csv` : 3 697 essais ;
- `best_per_study.csv`, `final_metrics.json`, `run.log`.

La première exécution (v1, 1 h, 5 modèles, 20 métriques seules) est conservée dans `results/classic_ml/ant_v1_1h/`.

Les données sont les CSV PROMISE bruts de `data_csv/`. Ils ont été vérifiés contre le kit (voir `data_csv/SOURCE.txt`).

## Données
- **Ant**, 5 versions (1.3 → 1.7), 20 métriques, label = bug > 0.
- 1 692 lignes. 195 doublons exacts sont retirés, il en reste 1 497 (349 avec bug, 1 148 sans).
- 38 lignes ont des métriques identiques mais des labels différents. Aucun modèle ne peut toutes les classer correctement.
- **Baseline « toujours sans bug » = 0,767.** Elle est sous 0,85, donc atteindre 89 % serait un vrai gain.

## Protocole
- Un test stratifié de 20 % (300 classes) est verrouillé. Les mêmes indices sont utilisés pour les deux jeux de variables.
- La recherche se fait uniquement sur les 80 % restants.
- Deux jeux de variables :
  - **base** : les 20 métriques ;
  - **history** : les 20 métriques + leurs valeurs dans la version précédente (en Δ), + `prev_bug` (la classe avait-elle un bug dans la version précédente), + `is_new`. Ce sont uniquement des informations passées, sans fuite du label.
- 6 modèles : LR, RF, XGBoost, LightGBM, SVM et MLP PyTorch sur GPU.
- 3 stratégies de déséquilibre : aucune, SMOTE, poids de classes.
- Total : 36 études Optuna (TPE) de 100 essais, soit 3 595 essais, plus un stacking par jeu de variables.
- Chaque essai est une validation croisée stratifiée en 10 plis. log1p, standardisation et SMOTE sont dans un pipeline imblearn, ajustés sur les plis d'entraînement seulement.
- Le seuil de décision est choisi sur les scores hors-pli (accuracy maximale).
- **GPU** : seul le MLP tourne sur la RTX 3080. Pour XGBoost, CUDA a été mesuré 2× plus lent que le CPU sur 1,2 k lignes ; l'option `--xgb-device cuda` reste disponible.

## Résultats
Le meilleur score de chaque étude en CV est compris **entre 0,794 et 0,808**. L'objectif de 0,89 n'a jamais été approché, et l'arrêt anticipé ne s'est jamais déclenché.

| Évaluation | Modèle | Accuracy | IC 95 % | Baseline | Précision | Rappel | F1 bug | AUC | TN FP / FN TP |
|---|---|---|---|---|---|---|---|---|---|
| CV 10 plis, base | LR L1, C = 1,98 | 0,802 | — | 0,767 | 0,594 | 0,477 | 0,529 | 0,767 | — |
| CV 10 plis, history | XGB, 150 arbres, prof. 3 | 0,808 | — | 0,767 | 0,664 | 0,355 | 0,463 | 0,776 | — |
| **Test 20 %, base** | LR L1 | **0,833** | [0,791 ; 0,876] | 0,767 | 0,679 | 0,543 | **0,603** | **0,847** | 212 18 / 32 38 |
| **Test 20 %, history** | XGB | **0,843** | [0,802 ; 0,884] | 0,767 | **0,829** | 0,414 | 0,552 | 0,836 | 224 6 / 41 29 |
| Temporel 1.3–1.6 → 1.7, base | LR L2, C = 0,14 | 0,811 | [0,782 ; 0,839] | 0,771 | 0,650 | 0,380 | 0,479 | 0,800 | 524 34 / 103 63 |
| Temporel 1.3–1.6 → 1.7, history | XGB, 100 arbres, prof. 5 | **0,818** | [0,790 ; 0,846] | 0,771 | 0,689 | 0,374 | **0,484** | **0,808** | 530 28 / 104 62 |

- **Meilleure accuracy de test : 84,3 %** (history + XGBoost), soit +7,7 points au-dessus de la baseline. Pour atteindre 89 %, il manque environ 4,7 points, et la borne haute de l'IC (88,4 %) reste sous l'objectif.
- **Effet des variables history :**
  - accuracy : +1 point sur le test aléatoire, +0,7 point sur le test temporel ;
  - précision : beaucoup plus élevée (0,83 contre 0,68), car le modèle ne signale que 35 classes, et 29 ont vraiment un bug ;
  - rappel : plus bas.

  Pour attraper le plus de bugs (F1), la LR sur les 20 métriques reste meilleure sur le test aléatoire.
- **MLP sur GPU** (meilleur : 0,7995) et **stacking** (0,800 / 0,797) : aucun ne dépasse les meilleurs modèles seuls. Combiner les modèles n'aide pas, parce qu'ils font tous les mêmes erreurs.
- Le test aléatoire mélange les versions : une même classe peut apparaître en train et en test avec des métriques proches. **Le test temporel est la mesure réaliste : 81,8 %**, soit +4,7 points au-dessus de la baseline.
- **Variables les plus importantes :**
  - SHAP du XGB history : rfc, loc, ce, cam, amc (test aléatoire) et rfc, ce, loc, cbo, cam (modèle temporel) ;
  - LR base : loc, wmc, rfc, amc, dit.

  Ce sont toujours la taille, la complexité et le couplage. `prev_bug` n'apparaît pas dans le top 5.

## Lecture
Sur Ant, avec ces métriques, 89 % d'accuracy n'est pas atteignable honnêtement :
- 6 familles de modèles, 3 stratégies de déséquilibre, 2 jeux de variables, un stacking et 3 600 réglages convergent tous vers ≈ 0,80 en CV ;
- en test, on obtient 0,81 à 0,84, soit +4 à +8 points au-dessus de la baseline.

Ces résultats sont cohérents avec la phase 1 (LR ≈ RF ≈ STAR) : un modèle linéaire suffit à extraire le signal des métriques CK. Pour aller plus loin, il faudrait plus d'information (historique de commits, churn, auteurs), et non un autre modèle.

## v3 : ajout des métriques de processus git (04/12/2026)
Ce sont les métriques `process`, extraites du dépôt git d'Apache Ant jusqu'au tag de chaque version (voir `data_csv/process/SOURCE.txt`). Pour chaque classe :
- commits, lignes ajoutées et supprimées, auteurs et correctifs depuis la version précédente ;
- les mêmes totaux depuis le début du projet ;
- l'âge du fichier et le temps depuis sa dernière modification.

Chaque métrique est exprimée en rang au sein de sa version. Le jeu `process` contient les 20 métriques, l'historique et ces 10 métriques git.

Commandes :
```bash
python classic_ml/process_metrics.py --repo <clone de github.com/apache/ant> --project ant
python classic_ml/train_classic.py --project ant --feature-sets process --trials 100 --time-limit-min 60 --out results/classic_ml_process
```

Le test est le même que pour les autres jeux de variables : les mêmes 300 classes. La recherche comprend 18 études et 1 800 essais, et a duré 40 min.

| Évaluation | Modèle | Accuracy | IC 95 % | Baseline | Précision | Rappel | F1 bug | AUC | TN FP / FN TP |
|---|---|---|---|---|---|---|---|---|---|
| CV 10 plis | XGB, poids de classes | **0,812** | — | 0,767 | 0,652 | 0,416 | 0,508 | 0,800 | — |
| **Test 20 %** | XGB, poids de classes | **0,850** | [0,810 ; 0,890] | 0,767 | 0,838 | 0,443 | 0,579 | **0,858** | 224 6 / 39 31 |
| Temporel 1.3–1.6 → 1.7 | XGB, poids de classes | 0,790 | [0,760 ; 0,820] | 0,771 | 0,706 | 0,145 | 0,240 | **0,825** | 548 10 / 142 24 |

- C'est la meilleure CV (0,812 contre 0,808) et le meilleur test aléatoire (0,850 contre 0,843). Le gain reste toutefois dans le bruit : la borne haute de l'IC atteint tout juste 0,89.
- Sur le test temporel, c'est la meilleure AUC (0,825 contre 0,808) : le classement des classes est meilleur. En revanche, l'accuracy baisse (0,790 contre 0,818). Le seuil de décision, choisi sur les anciennes versions (0,66), est trop strict pour la 1.7 : seuls 34 classes sont signalées et le rappel tombe à 14 %.
- Top 5 SHAP : rfc, loc, **commits**, **added**, amc. Les métriques git sont les plus importantes après la taille.
- Bilan : les métriques git apportent un signal réel mais en partie redondant avec la taille, puisque les grosses classes changent plus. Elles améliorent le classement (AUC), pas assez l'accuracy pour atteindre 89 %.

## v4 : règle de décision du test temporel choisie par validation « vers l'avant »
Script : `classic_ml/temporal_threshold.py`. Chaque modèle reste celui réglé sur les versions 1.3–1.6, sans changement.

Seule la règle de décision change. Elle est choisie sur des prédictions faites vers l'avant :
- entraînement 1.3–1.4, prédiction de 1.5 ;
- entraînement 1.3–1.5, prédiction de 1.6.

Trois règles sont comparées, et la gagnante est appliquée une seule fois à la 1.7 :
- le seuil issu de la CV ;
- le seuil optimisé sur ces prédictions ;
- une fraction fixe de classes signalées.

```bash
python classic_ml/temporal_threshold.py --run results/classic_ml/ant --run results/classic_ml_process/ant
```

| Variables (modèle) | Règle choisie | Accuracy 1.7 | F1 bug | AUC | TN FP / FN TP | Avant (acc / F1) |
|---|---|---|---|---|---|---|
| 20 métriques (LR) | seuil vers l'avant | 0,808 | 0,393 | 0,800 | 540 18 / 121 45 | 0,811 / 0,479 |
| **Historique (XGB)** | 16 % des classes signalées | **0,826** | 0,553 | 0,808 | 520 38 / 88 78 | 0,818 / 0,484 |
| Historique + git (XGB) | seuil vers l'avant | 0,814 | **0,571** | **0,825** | 499 59 / 76 90 | 0,790 / 0,240 |

Baseline sur la version 1.7 : 0,771.

**Meilleur test temporel : 82,6 % d'accuracy, F1 de 0,55.** Les modèles sont sauvegardés dans `model_temporal_<variables>_fwd.joblib`.

## Interface
La page **« Prédiction des bugs »** s'ajoute à l'application Streamlit (`pages/2_Prediction_des_bugs.py`). On la lance avec `streamlit run app.py`, puis on la choisit dans le menu de gauche. Elle a trois onglets :

1. **Prédire une version** :
   - choix d'un modèle sauvegardé, et d'une version d'Ant ou d'un CSV PROMISE à importer ;
   - liste des classes classées par probabilité de bug, avec un seuil réglable ;
   - accuracy, rappel, F1, AUC et matrice de confusion quand le label est connu ;
   - histogramme des probabilités et export CSV.

   La page avertit quand les classes affichées ont été vues à l'entraînement.
2. **Simuler une classe** : on saisit les 20 métriques et on obtient la probabilité de bug.
3. **Résultats de l'entraînement** :
   - tableau et graphique des évaluations finales, avec la baseline et l'objectif de 89 % ;
   - meilleure CV par modèle et par jeu de variables.

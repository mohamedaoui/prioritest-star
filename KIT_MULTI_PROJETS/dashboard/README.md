# Tableau de bord de démonstration : risque de bug d'une classe Java

```bash
cd KIT_MULTI_PROJETS
streamlit run dashboard/demo.py
```
Puis ouvrir http://localhost:8501. L'interrupteur **Mode sombre**, en haut à droite, change tout le thème : panneaux, champs, tableaux et graphiques. Le choix est mémorisé dans l'URL (`?theme=dark`), ce qui permet d'ouvrir directement http://localhost:8501/?theme=dark pour la démo.

## Contenu de l'écran
Design : fond doux, panneaux arrondis et une seule police. Le rouge et le vert sont réservés au verdict. Dans les graphiques, l'orange signifie « augmente le risque » et le bleu « diminue le risque » ; cette paire a été validée pour le daltonisme, en clair comme en sombre.

- **Gauche (70 %)** :
  - on colle du code Java, on dépose un fichier `.java` ou on choisit un exemple ;
  - le bouton **Analyser** fait calculer les métriques par CK, les convertit au format PROMISE et les donne au modèle ;
  - on obtient le verdict **RISQUÉ / PAS RISQUÉ** avec la confiance, les 5 valeurs SHAP principales et le tableau des 20 métriques ;
  - option de secours : saisie manuelle des métriques ou import d'un CSV PROMISE.
- **Droite (30 %)** : performance sur le jeu de test verrouillé : KPI avec la baseline, matrice de confusion, courbe ROC, importance globale (top 10). Ces chiffres sont lus dans `assets/model_performance.json`. Rien n'est ré-entraîné.

## Modèle
`results/classic_ml/ant/model_base.joblib` : régression logistique sur les 20 métriques. Résultats sur le test : accuracy 83,3 %, F1 bug 0,60, AUC 0,847, contre une baseline de 76,7 %.

C'est le meilleur modèle utilisable sur **une classe seule**. Les modèles « historique » et « git » ont besoin de la version précédente et du dépôt git du projet.

## CK → PROMISE
PROMISE a été calculé par ckjm sur le bytecode, alors que CK lit le code source. `calibrate_ck.py` a analysé une par une les 745 classes d'Ant 1.7 avec CK et ajusté une correspondance pour chaque métrique. Aucun label n'est utilisé.
- Le même modèle obtient une **AUC de 0,827 avec les métriques CK, contre 0,831 avec les métriques PROMISE**.
- `ca`, `noc` : ces métriques dépendent du reste du projet. Elles sont **estimées** par la médiane d'Ant.
- `ic`, `cbm`, `mfa` : estimées de la même façon si la classe a une classe parente.
- `cbo`, `dit` : **partielles**.

## Fichiers à préparer une seule fois
```bash
python dashboard/calibrate_ck.py --repo <clone de github.com/apache/ant>   # -> assets/ck_calibration.json
python dashboard/prepare_dashboard.py                                      # -> assets/model_performance.json
```
Il faut Java (testé avec Java 25) et `tools/ck/ck.jar` : CK 0.7.0, de Maven Central, SHA-1 4c6e012e0fe3525c98f4cd4794336ed93faa1378.

Exemples de démo : `examples/`. Captures : `captures/`.

## Version 2 (05/12/2026)
- Nouveau design : style « rapport d'inspection » (police IBM Plex Sans, chiffres et code en IBM Plex Mono, filets fins,
  étapes numérotées 01–04, jauge de probabilité avec le seuil, phrase d'explication, fiche du modèle à droite).
- Imports corrigés :
  - fichiers `.java` enregistrés sous Windows (BOM, CRLF) ;
  - Java récent (records, `switch` en expression, blocs de texte) : analyseur de secours quand javalang (Java 8) échoue ;
  - CSV avec `;` et virgules décimales (Excel français), et format PROMISE d'origine (`name, version, name.1, …`) ;
  - un CSV déposé dans l'onglet « Code Java » ouvre l'onglet « Fichier CSV ».
- Captures : `captures/clair_accueil.png`, `clair_classe_complexe.png`, `sombre_classe_simple.png`, `sombre_import_csv.png`.

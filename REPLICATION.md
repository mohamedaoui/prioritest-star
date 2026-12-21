# Paquet de réplication — PRIORITEST-STAR

Ce paquet permet de refaire, à partir du dépôt seul, les résultats du point 1 (configuration finale et passage unique
sur les six projets réservés) et du point 4 (test de faisabilité).

## Environnement

- Python 3.13 ; scikit-learn 1.9.1, numpy 2.5.3, pandas 3.0.5, scipy 1.18.1, torch 2.15 (CPU suffit), imbalanced-learn
  (SMOTE, pour Rhazi). Liste complète : `KIT_MULTI_PROJETS/requirements.txt`.
- Deux cœurs suffisent : `freeze` ≈ 1 min, `check` ≈ 1 min, `heldout` ≈ 2 min, `faisabilite.py` ≈ 3 min.

```bash
pip install -r KIT_MULTI_PROJETS/requirements.txt
cd KIT_MULTI_PROJETS
```

## Données

- PROMISE (20 métriques et label) : `data_csv/<projet>/<projet>-<version>.csv` ; source dans `data_csv/SOURCE.txt`.
- Historique Git par classe et par version : `data_csv/git2/` ; graphe d'imports : `data_csv/graph/` ;
  co-modification : `data_csv/cochange/` ; activité récente : `data_csv/recent/`.
- Empreintes SHA-256 de tous les fichiers de données : `REPLICATION_SHA256.txt`
  (vérifier avec `cd KIT_MULTI_PROJETS/data_csv && sha256sum -c ../../REPLICATION_SHA256.txt`).

## Étapes

| Étape | Commande | Sortie |
|---|---|---|
| Garde-fou anti-fuite | `python -m pytest tests/test_etape6_leakage.py` | 3 tests verts |
| Validation (tâches A–D) | `python etape6.py A/strict/B/B2/D --project ant` (puis `camel`) ; `python etape6.py report` | `results/etape6/`, `ETAPE6_VALIDATION.md` |
| Figer la configuration | `python final_config.py freeze` | `results/final/config_final.json`, `freeze.json` |
| Vérifier le script final sur Ant et Camel | `python final_config.py check` | `results/final/check.json` (`ok: true`) |
| Passage unique (6 projets réservés) | `FINAL_GO=1 python final_config.py heldout` | `results/final/heldout.json`, `FINAL_HELDOUT.md`, `tab_final.tex`, `fig_final.png` |
| Test de faisabilité (point 4) | `python faisabilite.py` | `results/faisabilite/`, `FAISABILITE.md` |

`freeze` lit les caches de Rhazi de la tâche B (`results/etape6/cache/B_*`) ; ils sont versionnés.
`heldout` refuse de tourner sans `FINAL_GO=1`, ou si `results/final/heldout.json` existe déjà.

## Traçabilité (commits datés)

| Commit | Contenu |
|---|---|
| `4e6ef2a` | règles du test de faisabilité, avant exécution |
| `d511a26` | règles de la configuration finale, avant exécution |
| suivant | configuration figée (`config_final.json`, daté 2026-12-21) et ce paquet, avant le passage unique |

## Configuration figée (résumé)

Entrées R0 + label de la version précédente ; LR3 (C = 0,003) et ExtraTrees ET3 (min_samples_leaf = 10, 5 graines) ;
ensemble = rang moyen de LR3 et ET3, LR3 seule pour les classes sans historique Git ; Rhazi non retenu (AP de
validation 0,500 contre 0,523 sans lui) ; γ = 1. Validation (moyenne Ant + Camel) : AP 0,523, R@20 0,415, Popt 0,729.

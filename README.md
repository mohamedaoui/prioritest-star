# PRIORITEST-STAR

**Quelles classes Java un testeur doit-il inspecter en premier, quand il n'a le temps de lire qu'une partie du code ?**

PRIORITEST-STAR est un modèle d'apprentissage profond qui classe les classes d'un projet Java selon leur risque de
contenir un défaut. En inspectant le haut du classement, on trouve le plus de défauts possible avec un budget
d'inspection fixé, mesuré en lignes de code.
C'est le projet PFA (capstone) de 5e année, option Data & IA, à l'EMSI Marrakech.

> **Où lire quoi**
> - Rapport final au format IEEE (10 pages) : [`rapport/rapport_ieee/main.tex`](rapport/rapport_ieee/main.tex), aussi sur Overleaf (« PRIORITEST-STAR — Rapport final (IEEE) »)
> - Rapport complet (46 pages) : [`rapport_prioritest_star.pdf`](rapport_prioritest_star.pdf) · article IEEE : [`rapport/article_ieee/main.tex`](rapport/article_ieee/main.tex)
> - Validation demandée par l'encadrante, étape par étape : [section 5 bis](#5-bis-validation-progressive-fiche-de-remarques) ci-dessous
> - Plan directeur : [`ARCHITECTURE.md`](ARCHITECTURE.md) · résultats détaillés : `KIT_MULTI_PROJETS/*.md`
>
> **Branches** : **`main` = projet complet** (étapes 1 à 5, relecture, rapport IEEE, application) · `etape3` = même contenu (branche de travail) · `etape2-rhazi` = étapes 1 et 2 seulement.


---

## 1. Le problème, simplement

Tester et relire du code coûte cher, et une équipe n'a jamais le temps de tout inspecter.
La **prédiction de défauts** utilise des mesures du code pour deviner quelles parties ont le plus de chances d'être
défectueuses, afin d'y consacrer l'effort en priorité.

Deux choses rendent ce projet plus exigeant qu'un simple classifieur « défectueuse / saine » :

1. **C'est un problème de classement sous budget.** Les grandes classes sont plus souvent défectueuses, mais elles
   coûtent aussi plus cher à lire. Un bon modèle doit trouver beaucoup de défauts *par ligne inspectée*, pas seulement
   beaucoup de défauts. C'est l'évaluation **sensible à l'effort**.
2. **Le code a une histoire et une structure.** Une classe n'est pas une ligne isolée dans un tableau. Elle évolue
   d'une version à l'autre (son *historique*) et elle importe d'autres classes (ses *dépendances*). STAR cherche à
   exploiter les deux.

## 2. Les données

Les données proviennent du jeu **PROMISE** : des projets Java open source (Ant, Camel, POI, JEdit, Xalan…) mesurés sur
plusieurs versions.

| Élément | Signification |
|---|---|
| **20 métriques par classe** | Mesures orientées objet classiques : taille (LOC), complexité (WMC, max_cc), couplage (CBO, Ca, Ce, RFC), cohésion (LCOM, CAM), héritage (DIT, NOC)… |
| **Fenêtre de 3 versions** | Pour une version *cible* t, les métriques de la même classe en t−2, t−1 et t, d'où un tenseur `X[N, 3, 20]`. Seules les classes présentes dans les 3 versions sont gardées. |
| **Label** | 1 si la classe a au moins un défaut enregistré dans la version t. |
| **Graphe d'imports** | Une arête A → B quand la classe A importe la classe B dans la version t. Il est extrait du code source et ne donne qu'une vue *partielle* des dépendances réelles. |
| **LOC** | Nombre de lignes de code de chaque classe, utilisé comme coût d'inspection. |

Le protocole est **chronologique**. Sur Ant, le modèle est entraîné sur la version 1.5, les réglages sont choisis sur
la 1.6, et il est testé **une seule fois** sur la 1.7.
Le modèle *détecte* les défauts de la version observée ; il ne **prédit pas** la version suivante (règle R1 de
`ARCHITECTURE.md`).

## 3. Le modèle : STAR

```
 métriques sur 3 versions ──► TCN causal ──────────────► zT  (vue temporelle : comment la classe a évolué)
                                                            │
 métriques de la version t + graphe d'imports ──► GraphSAGE ──► zS  (vue structurelle : où se situe la classe)
                                                            │
                     a = cos(zT, zS)   ◄── degré d'accord entre les deux vues
                     (α, β) = softmax(MLP[zT, zS, a])        fusion guidée par la similarité
                     z = α·zT + β·zS
                                                            │
     tête de risque ─► probabilité de défaut (perte BCE)     tête de classement ─► classement par paires (RankNet)
```

| Bloc | Rôle | Pourquoi |
|---|---|---|
| **TCN causal** (convolution temporelle, noyau 2, dilatations 1 et 2) | Lit les 3 versions dans l'ordre, sans jamais regarder vers l'avant | Les classes instables ou en croissance sont plus risquées |
| **GraphSAGE** (2 couches d'agrégation par moyenne) | Combine chaque classe avec les classes qu'elle importe | Couplage et position dans l'architecture |
| **Fusion guidée par la similarité** | Pondère les deux vues selon leur accord cos(zT, zS) | Faire davantage confiance à une vue quand les deux concordent |
| **InfoNCE inter-vues** (perte contrastive) | Rapproche zT et zS d'une *même* classe, éloigne les autres classes | Aligne les deux vues |
| **RankNet** | Apprend qu'une classe défectueuse doit être mieux notée qu'une classe saine | Le but final est un classement |

Perte totale : `BCE + λc·InfoNCE + λr·RankNet`, plus éventuellement un terme d'entropie de la porte qui maintient les
deux vues en usage.

**Positionnement.** Rhazi et al. (2026, *Science of Computer Programming*) apprennent des similarités *entre classes
différentes* avec une attention inter-échantillons et un vote des plus proches voisins. STAR reprend l'idée
d'apprendre des similarités, mais entre *deux vues d'une même classe*. Ce n'est pas une reproduction de cet article.

## 4. Comment les résultats sont mesurés

| Métrique | Question à laquelle elle répond |
|---|---|
| **AP** (précision moyenne) | Les classes défectueuses sont-elles bien classées au-dessus des saines ? (métrique principale de détection) |
| ROC-AUC | Même idée, moins sensible à la proportion de défauts |
| **Popt** | Aire sous la courbe « défauts trouvés en fonction du % de code inspecté », normalisée : 1 = parfait, 0,5 ≈ hasard, 0 = pire cas |
| **Recall@20 % LOC** | Part des défauts trouvés après avoir lu 20 % des lignes de code |
| IFA | Nombre de classes saines inspectées avant le premier défaut |

Pour les métriques d'effort, les classes sont inspectées par ordre de **risque ÷ LOC** (risque par ligne).

Chaque chiffre est donné en **moyenne ± écart-type sur 10 graines**, avec un **intervalle de confiance à 95 % par
bootstrap**, et les modèles sont comparés par des **tests statistiques appariés**.
Rien n'est réglé sur la version de test : quatre tests automatiques le vérifient (`tests/test_no_leakage.py`).

## 5. Ce qui a été trouvé

| Étude | Résultat |
|---|---|
| **Ablation sur Ant** (phase 1) | Chaque mécanisme de STAR a été ajouté un par un, avec le même budget de réglage pour chaque variante. **Aucun n'apporte de gain significatif sur Ant** : toutes les variantes font jeu égal avec la régression logistique (AP ≈ 0,80). Random Forest et ExtraTrees sont les meilleurs modèles sensibles à l'effort (Popt 0,75). |
| **Effort appris dans le modèle** (phase 2) | Aucun gain. Le modèle converge vers la règle simple « risque ÷ LOC ». |
| **Entraînement avec 9 autres projets** (phase 3) | N'aide pas Ant (les projets diffèrent), mais **STAR supporte bien mieux les données mélangées qu'un modèle linéaire**. |
| **Améliorations de la fusion / du contraste** (phase 4) | Pertes contrastives sans faux négatifs et supervisées : neutres. **L'entropie de la porte** équilibre les deux vues sans coût (retenue). |
| **Autres projets** (étape 6.3) | **Sur Camel, STAR avec le graphe bat significativement la régression logistique (+0,066 d'AP)**. Sur POI, STAR entraîné avec des données d'autres projets est le meilleur modèle (AP 0,920). La version de test de JEdit n'a que 5 défauts et n'est pas interprétable. |
| **Réglage sur les données du projet** (étape 5.5, Camel) | Tous les réseaux progressent ; STAR bat alors la régression logistique en AP (**+0,056 à +0,091**, p < 0,05), dès le TCN seul. L'apport propre du graphe n'est pas significatif, et aucun modèle ne bat LR au rappel à 20 % des LOC. RankNet dégrade de nouveau les résultats. POI reste à exécuter. |
| **Pourquoi le graphe aide sur Camel** (étape 7.3) | Sur Camel, les classes isolées ne sont presque jamais défectueuses (1,3 % contre 26 % pour les connectées). Le graphe capte ce signal ; sur Ant, le contraste est faible (×1,7 contre ×20). |

**À retenir.** La valeur de STAR **dépend du projet** :
- la connectivité sépare les classes risquées des classes sûres sur Camel, mais l'apport du graphe au modèle n'est pas encore démontré ;
- le modèle exploite mieux qu'un modèle linéaire les données d'autres projets ;
- combiné à des modèles tabulaires simples, il améliore le classement sensible à l'effort (Ant, Camel).

Sur un petit projet comme Ant (118 classes d'entraînement), des modèles simples font aussi bien. C'est présenté
honnêtement plutôt que caché.

## 5 bis. Validation progressive (fiche de remarques)

L'encadrante a demandé de valider les améliorations **une à une, dans cet ordre**. Chaque étape garde les mêmes
classes, le même réglage sur une version de validation et des écarts appariés (bootstrap sur les classes).

| Étape | Ce qui a été fait | Résultat | Compte rendu |
|---|---|---|---|
| **1. Corrections** | Tableaux recalculés avec la probabilité moyenne des 10 graines (et non le rang moyen), InfoNCE écrite symétrique, tests sur les classes et non sur les graines | Aucun modèle ne bat la régression logistique au rappel à 20 % des LOC ; l'apport du graphe devient « à confirmer » | `CORRECTIONS_ETAPE1.md` |
| **2. Rhazi et al.** | Méthode réimplémentée (D = 64, attention 4 têtes, cosine embedding loss, SMOTE, vote des N voisins) sur nos partitions chronologiques | Meilleure que STAR sur Ant (rappel à 20 % des LOC +0,069, p = 0,037), moins bonne sur Camel (AP −0,098, p = 0,001). Enrichie par Git et le graphe sur toutes les classes d'Ant : +0,138 d'AP | `KIT_MULTI_PROJETS/RHAZI_RESULTS.md` |
| **3a. TCN ou variations ?** | Mêmes classifieurs, seules changent les variables temporelles (T0 aucune, T1 versions brutes, T2 différences, T3 TCN) | Aucune variable temporelle n'améliore le rappel sous budget ; le TCN ne bat pas l'approche simple | `KIT_MULTI_PROJETS/TCN_VS_DELTAS.md` |
| **3b. Historique Git** | Dépôts Apache clonés ; activité, développeurs, défauts antérieurs, co-modification, calculés avant chaque tag | Sur toutes les classes : **+0,04 à +0,09 d'AP** sur Ant et Camel (p ≤ 0,01) ; l'activité de modification porte le gain | `KIT_MULTI_PROJETS/GIT_ABLATION.md` |
| **3c. Graphe d'imports** | Descripteurs simples et GraphSAGE, chacun contre un graphe réordonné à degrés constants | Sur Camel, les descripteurs captent un vrai signal de voisinage (+0,069 d'AP) ; GraphSAGE non ; rien sur Ant | `KIT_MULTI_PROJETS/GRAPH_TEST.md` |
| **3d. TabPFN, CodeBERT** | Script TabPFN prêt | Non exécuté : poids sur Hugging Face, inaccessible depuis l'environnement de calcul. CodeBERT reporté à la demande de l'encadrante | `KIT_MULTI_PROJETS/tabpfn_compare.py` |
| **4. Fusion adaptative** | Trois vues (statique, évolutive, relationnelle) avec masques, fusion adaptative, SupCon, alignement fixe ou pondéré | Aucun gain significatif sur les fusions simples ni sur ExtraTrees avec les mêmes entrées | `KIT_MULTI_PROJETS/ADAPTIVE_FUSION.md` |
| **5. Confirmation** | Six projets réservés (Xalan, Xerces, POI, Synapse, Velocity, Log4j), protocole versionné **avant** les résultats | **Aucun modèle ne bat de façon fiable la régression logistique** ; à classifieur égal, l'enrichissement aide ExtraTrees en moyenne (+0,025 d'AP, IC 95 % [+0,006 ; +0,044]) | `KIT_MULTI_PROJETS/PROTOCOLE_CONFIRMATION.md`, `CONFIRMATION.md` |

**Conclusion du projet.** Trier les classes par risque par ligne de code compte plus que le choix du modèle (2,5 fois
plus de défauts trouvés à 20 % du code). Une régression logistique bien réglée sur les 20 métriques reste la référence
la plus stable entre projets. L'historique Git est l'information nouvelle la plus utile, mais son apport dépend du
projet. Recommandation : régression logistique triée par densité de risque, complétée par ExtraTrees sur les trois
vues quand l'historique Git est disponible.

## 5 ter. Après relecture (retour de l'encadrante, 11/12/2026)

| Point | Ce qui a été fait | Résultat |
|---|---|---|
| POI 3.0 parmi les projets réservés | H1–H4 refaits sur 5 projets (`python confirm.py --subsets`) | H1, H2 inchangées ; H3a +0,045 (5/5 projets) ; H4 +0,020 (p = 0,034, Wilcoxon 0,44) |
| Conversion CK ajustée sur Ant 1.7 | Ajustée sur Ant 1.6 (`dashboard/calibrate_ck.py`) | AUC sur 1.7 : 0,817 avec CK contre 0,805 avec PROMISE |
| LR du test aléatoire dans l'application | LR entraînée sur Ant 1.3–1.6 (`dashboard/prepare_dashboard.py`) | 81,1 % d'accuracy, AUC 0,800 sur Ant 1.7 |
| Xalan, Log4j (> 90 % défectueuses) | Étape 5 recalculée sans eux | H3 reste positive, H4 n'est plus significative |
| P1 normalisation par version, P2 classes nouvelles, P3 co-modification | `retour_encadrante.py`, mêmes entrées pour la fusion et les références | Aident sur Camel (+0,04 à +0,07 d'AP), pas sur Ant ni sur les projets réservés ; la règle fixée à l'avance garde R0 |
| Évaluation sous budget | ManualUp, CBS+, EALR, LR AutoSpearman | ManualUp (plus petites classes d'abord) fait jeu égal avec le meilleur modèle |

Données Git revues (`classic_ml/git_features_v2.py`) : dates de sortie fiables, cinq commits postérieurs à la sortie
d'Ant 1.7 exclus, commits de masse exclus. Détails : `KIT_MULTI_PROJETS/RETOUR_ENCADRANTE.md`,
`CONFIRMATION_SOUS_ENSEMBLES.md` et la section « Après relecture » du rapport IEEE. TabPFN : `notebooks/TabPFN_Colab.ipynb`.

## 5 quater. Deuxième relecture : tâches A à D (17/12/2026)

Tout se fait sur les versions de **validation** : la version de test n'est jamais lue (`tests/test_etape6_leakage.py`).
Règles de choix fixées avant calcul (commit `5a1152a`). Script : `KIT_MULTI_PROJETS/etape6.py` ; tableaux :
`KIT_MULTI_PROJETS/ETAPE6_VALIDATION.md` et la section « Deuxième relecture » du rapport IEEE.

| Tâche | Ce qui a été fait | Résultat (AP moyenne des plis de validation) |
|---|---|---|
| A. Réglage sur plusieurs versions | Deux plis par projet (Ant 1.3–1.4 → 1.5, 1.3–1.5 → 1.6 ; Camel 1.0 → 1.2, 1.0–1.2 → 1.4), entraînement sur toutes les versions antérieures | LR et ET3 au niveau de la fusion (Ant : LR 0,504, fusion 0,486 ; Camel : ET3 0,496, fusion 0,484) |
| B. Rhazi et al. sur toutes les classes | 20 métriques et version enrichie ; découpage aléatoire (80/20, 9 graines) contre chronologique | Rhazi en dessous de la LR (Ant 0,434 contre 0,504) ; l'aléatoire change peu l'AP mais varie beaucoup d'une graine à l'autre |
| C. TabPFN (Colab, GPU) et LightGBM, exposant γ | Mêmes entrées et plis que ET3 ; γ dans {0 … 1,5} choisi sur le Popt | Aucun ne dépasse ET3 (TabPFN 0,416 / 0,452) ; gain de γ ≤ 0,030 de Popt |
| D. Label précédent, activité 30 / 90 jours | Ajoutés un groupe à la fois | Le label précédent aide Camel (+0,04 pour LR3 et la fusion) ; l'activité récente non |

Relancer : `python etape6.py A --project ant` (idem `strict`, `B`, `B2`, `D`, puis `report` et `latex`).
Sur Colab : `notebooks/Retour_17-12_taches_A-D_Colab.ipynb` (code, relance des parties rapides, tous les tableaux).

**Modèle de l'application.** `KIT_MULTI_PROJETS/app_model/app_model_select.py` choisit le modèle (20 métriques, seules
utilisables à partir de code collé) et son seuil sur Ant 1.3–1.6 uniquement (deux plis), puis l'évalue une fois sur
Ant 1.7 : LR équilibrée (C = 0,01, seuil 0,66), **81,8 % d'accuracy, AUC 0,810** (contre 81,1 % et 0,800 pour le modèle
actuel). Ant 1.7 avait déjà servi : chiffre indicatif. L'application n'a pas encore été basculée sur ce modèle.

**Présentation.** `presentation/PRIORITEST-STAR - Avancement et experimentation.pptx` (19 diapositives, dont la partie
expérimentation et validation), régénérée par `presentation/build_deck.js`.

## 6. Plan du dépôt

```
ARCHITECTURE.md              plan directeur : règles, avancement, architecture, étapes restantes
README.md                    ce fichier
rapport/                     rapport LaTeX (+ PDF, figures)
FICHE / GUIDE / LIRE_EN_PREMIER   documents du sujet fournis par l'encadrant
KIT_MULTI_PROJETS/
├── data/                    fenêtres PROMISE (.npz) de 10 projets + graphes temporels + manifestes
├── prepare_multi.py         reconstruit data/ à partir de l'archive PROMISE
├── src/model.py             STAR : TCN, GraphSAGE, porte de fusion, InfoNCE / contraste supervisé, RankNet, entropie de la porte
├── src/train.py             chargement des données et métriques (AP, Recall@LOC, accuracy/MCC avec seuil choisi sur la validation)
├── src/stats.py             Popt, IFA, IC par bootstrap, bootstrap apparié, Wilcoxon, delta de Cliff, Scott-Knott ESD
├── run_star.py              ablations A1–A8 (un mécanisme par étape)
├── explore_val.py           recherche d'hyperparamètres sur la seule version de validation
├── train_final.py           STAR-R : ensemble de 10 graines + mélange choisi sur la validation, test unique
├── compare_fair.py          phase 1  — comparaison équitable, à réglage égal, avec statistiques
├── effort_star.py           phase 2  — STAR-E, terme d'effort appris dans le modèle
├── more_data.py             phase 3  — entraînement inter-projets
├── improve_star.py          phase 4  — améliorations de la fusion / du contraste
├── transfer_study.py        étape 6.3 — Camel, POI, JEdit avec réglages figés depuis Ant
├── retune_project.py        étape 5.5 — réglage à l'intérieur de la version d'entraînement de chaque projet
├── graph_analysis.py        étape 7.3 — statistiques des graphes et apport du graphe
├── sk_rank.py               étape 6.2 — classement Scott-Knott ESD
├── corrections_etape1.py    validation 1 — tableaux recalculés à partir des probabilités sauvegardées
├── rhazi.py, compare_rhazi.py, rhazi_full.py   validation 2 — Rhazi et al. (fenêtres, puis toutes les classes)
├── tcn_vs_deltas.py         validation 3a — TCN contre variations simples (T0–T3)
├── classic_ml/git_features.py, classic_ml/import_graph.py   validation 3b/3c — extraction Git et graphe par tag
├── git_ablation.py, git_ablation_full.py       validation 3b — ablation des familles Git
├── graph_test.py            validation 3c — descripteurs, GraphSAGE et graphe réordonné
├── tabpfn_compare.py        validation 3d — comparaison avec TabPFN (prêt, non exécuté)
├── adaptive_fusion.py       validation 4 — fusion adaptative à trois vues, SupCon, alignement
├── confirm.py               validation 5 — confirmation sur six projets réservés
├── app.py, ui.py, views/    application Streamlit : accueil, priorisation, prédiction des bugs, modèle final ;
│                            style commun et mode sombre (interrupteur dans la barre latérale)
├── analyse_star.py          figures : courbe effort–rappel, poids de fusion, liste priorisée
├── tests/                   36 tests unitaires (modèle, métriques, statistiques, absence de fuite)
├── notebooks/               notebook Google Colab
├── results/                 tous les chiffres du rapport (json / csv / points de contrôle)
└── *_RESULTS.md, GRAPH_ANALYSIS.md   un compte rendu par étude
```

## 7. Les outils et leur rôle

| Outil | Rôle dans le projet |
|---|---|
| **Python 3** | Tout |
| **PyTorch** | Le réseau STAR (TCN, GraphSAGE écrit à la main, pertes), entraînement sur CPU ou GPU |
| **scikit-learn** | Références (régression logistique, Random Forest, ExtraTrees, gradient boosting) et métriques (AP, ROC-AUC, MCC) |
| **SciPy** | Test des rangs signés de Wilcoxon, ANOVA de Scott-Knott |
| **NumPy / pandas** | Manipulation des données, rééchantillonnage bootstrap |
| **Matplotlib** | Figures du rapport |
| **Streamlit + Altair** | Application interactive pour les testeurs |
| **joblib** | Sauvegarde des modèles tabulaires |
| **unittest** | Tests automatiques, y compris les tests de protocole |
| **Google Colab** | Exécuter le notebook sans installation locale |
| **LaTeX (Overleaf)** | Le rapport |
| **Git / GitHub** | Gestion de versions ; chaque résultat du rapport est versionné dans `results/` |

## 8. Lancer le projet

**Sous Windows, en un double-clic** : `run_prioritest.bat` (à la racine) récupère la branche `etape3` dans
`D:\prioritest-star-pfa-etape3`, crée un environnement Python sur D: (PyTorch CPU), lance les tests, STAR-R sur Ant
et le rapport de l'étape 5, écrit le journal `run_log.txt`, puis ouvre le tableau de bord sur http://localhost:8501.


```bash
cd KIT_MULTI_PROJETS
pip install -r requirements.txt
python -m unittest discover -s tests -v       # 36 tests
python compare_fair.py --project ant          # phase 1 (~6,5 min CPU)  → results/phase1, PHASE1_RESULTS.md
python effort_star.py --project ant           # phase 2 (~4 min)
python more_data.py --project ant             # phase 3 (~4 min)
python improve_star.py --project ant          # phase 4 (~5 min)
python transfer_study.py                      # étape 6.3 (~5 min)
python retune_project.py --projects camel poi # étape 5.5 (~6 min par projet)
python graph_analysis.py                      # étape 7.3 (15 s)
python sk_rank.py                             # étape 6.2 (quelques secondes, après 5.5)
python train_final.py --project ant --groups 5 --ens 10 && python analyse_star.py --project ant
streamlit run app.py                          # l'application : accueil, priorisation, prédiction, modèle final ; mode sombre

# Validation progressive (fiche de remarques)
python corrections_etape1.py                                  # 1 — secondes
python compare_rhazi.py --project ant                         # 2 — idem camel ; rhazi_full.py pour toutes les classes
python tcn_vs_deltas.py --project ant                         # 3a — idem camel
python classic_ml/git_features.py --repo <clone.git> --project ant   # 3b — extraction (clone Apache nécessaire)
python git_ablation_full.py --project ant                     # 3b — idem camel
python graph_test.py --project camel                          # 3c
python adaptive_fusion.py --project ant                       # 4 — ~40 min sur 1 cœur ; idem camel
python confirm.py --project velocity --models all             # 5 — idem pour les cinq autres projets réservés
python confirm.py --report                                    # 5 — tableaux et hypothèses
```

Lancer la phase 1 en premier : les phases 2, 3 et 6.3 lisent ses réglages figés. Aucun GPU n'est nécessaire ; chaque
étude tourne en quelques minutes sur 2 cœurs CPU.

## 9. Limites

- **Détection, pas prévision** : les métriques de la version t servent à trouver les défauts de la version t.
- Le graphe d'imports est **partiel** : imports explicites seulement, sans appels de méthodes ni arêtes d'héritage.
- Les fenêtres strictes **excluent les classes nouvelles** ; les études 3b à 5 évaluent donc aussi sur toutes les
  classes. Les classes nouvelles restent le point dur (AP ≈ 0,30 sur Ant).
- Une seule version de validation par projet rend le réglage fragile (la fusion adaptative gagnait en validation,
  pas en test).
- Deux versions de test réservées (Xalan 2.7, Log4j 1.2) ont plus de 90 % de classes défectueuses ; le source de 65 %
  des classes de Xerces 1.4.4 n'est pas retrouvé au tag. Avec six projets, un test de Wilcoxon a peu de puissance.
- Les défauts antérieurs sont repérés par mots-clés dans les commits, sans lien avec le gestionnaire de tickets.

## 10. Références

- Moser, Pedrycz, Succi (2008) : métriques de changement. Zimmermann et Nagappan (2008) : graphes de dépendances.
- Rhazi, Banouar, Toure, Raghay (2026). *Software defect prediction via contrastive similarity learning and inter-sample attention.* Science of Computer Programming 254, 103534.
- Kamei et al. (2013), Mende et Koschke (2010) : prédiction de défauts sensible à l'effort (Popt).
- Bai, Kolter, Koltun (2018) : réseaux convolutifs temporels. Hamilton, Ying, Leskovec (2017) : GraphSAGE.
- van den Oord et al. (2018) : InfoNCE. Khosla et al. (2020) : apprentissage contrastif supervisé.
- Jeux de données PROMISE / tera-PROMISE (Jureczko et Madeyski).

## 5 quinquies. Retour du 20/12 : points 1 à 4

| Point | État | Fichiers |
|---|---|---|
| 1. Configuration finale figée | Figée le 21/12 sur la validation d'Ant et Camel : R0 + label précédent, ensemble LR3 + ET3 (rangs), LR3 seule sans historique Git, sans Rhazi, γ = 1 (AP de validation 0,523). Script vérifié sur Ant et Camel. Passage unique sur les 6 projets réservés fait le 21/12 : AP moyenne 0,780 (LR3 0,773, ET3 0,787, LR 20 métriques 0,794) ; l'ensemble ne dépasse pas la LR sur les 20 métriques (`FINAL_HELDOUT.md`). | `KIT_MULTI_PROJETS/final_config.py`, `results/final/`, `REPLICATION.md` |
| 2. Trois corrections du rapport | Faites (tableau XIII, tâche D, section IX reportée, coquille). | `rapport/rapport_ieee/main.tex` |
| 3. Nouveau jeu jamais vu | Yatish et al. 2019 : 7 projets, 25 versions extraites (liste fixée avant extraction) ; Wicket et Groovy à problème ; Herbold non récupéré (Zenodo inaccessible). Aucun modèle. | `KIT_MULTI_PROJETS/nouveau_jeu/` |
| 4. Test de faisabilité | Arrêt : Spearman +0,19 [−0,37 ; +0,61], le décalage Git ne prévoit pas le gain. | `KIT_MULTI_PROJETS/FAISABILITE.md` |

## 5 sexies. Retour du 21/12

| Point | Résultat | Fichiers |
|---|---|---|
| 1. Run final complet | Sur les 6 projets réservés, Final contre Rhazi 20 métriques : AP −0,022 [−0,045 ; +0,001] (3/6 projets), R@20 +0,016, Popt +0,019 [+0,006 ; +0,032] ; contre Rhazi enrichi : AP +0,019 ; contre ManualUp : AP +0,201, R@20 −0,030 ; contre EALR : AP −0,024, R@20 +0,134. Aussi sans POI et sans Xalan ni Log4j. | `KIT_MULTI_PROJETS/FINAL_COMPARE.md` |
| 2. Décisions Yatish | Commitées avant les résultats. Wicket relié (95 à 100 % d'historique), Groovy trié par date (fenêtre de 1.6-beta-2 = 0 jour, signalé), Lucene 3.1 gardée (70 défauts). Herbold : archive de 616 Mo sur Zenodo, à télécharger depuis une autre machine. | `KIT_MULTI_PROJETS/nouveau_jeu/DECISIONS.md`, `EXTRACTION.md` |
| 3. Faisabilité v2 | Règle prudente contre LR : AP +0,006 [+0,002 ; +0,010], R@20 +0,001 ; critère passé de justesse ; sous ET3 en AP (−0,010). | `KIT_MULTI_PROJETS/FAISABILITE_V2.md` |

# Point 3 : extraction du nouveau jeu (Yatish et al. 2019) — aucun modèle

Liste et règles fixées avant extraction : `PROJETS.md` (commit `18bd9dd`). Extraction : `extract.py` (scripts existants : CK au tag, `git_features_v2`, graphe d'imports, co-modification). Label : `RealBug` (version affectée la plus ancienne).

## Bilan

- 7 projets, 25 versions, 40687 fichiers Java dans le jeu de Yatish, **39607 lignes gardées** (97.3%).
- Pertes à l'appariement : fichiers hors racine de paquet (surtout JRuby, 44 à 64 par version : sources hors `org/…`), clés en double (surtout Lucene 3.1 : 388 lignes, Lucene et Solr fusionnés, copies `backwards/`), fichiers sans classe de premier niveau dans CK (`package-info.java`, annotations).
- Historique Git retrouvé pour 89 à 100 % des classes, sauf Wicket (voir ci-dessous).

## Projets à problème

| Projet | Problème | Conséquence |
|---|---|---|
| **Wicket** (avant décisions) | Paquet renommé `wicket.*` → `org.apache.wicket.*` à l'entrée à Apache, dans un commit de masse (exclu des comptes, ≥ 200 fichiers). | Historique Git coupé : 0,1 % des classes avec historique en 1.3.0-incubating-beta-1, 55 % en 1.3.0-beta2 ; variables Git et co-modification inutilisables pour ces deux versions. |
| **Groovy** (avant décisions) | L'ordre des versions du jeu (1.5.7, 1.6-beta-1, 1.6-beta-2) n'est pas chronologique : 1.5.7 (09/10/2008, branche de maintenance) sort après 1.6-beta-1 (02/05/2008). | Fenêtre négative (−160 j) pour 1.6-beta-1 ; il faut réordonner (1.6-beta-1, 1.5.7 ou 1.6-beta-2) ou traiter les deux branches à part avant tout modèle. |
| **Lucene** | 3.1 est la première version du dépôt fusionné Lucene + Solr ; le jeu de Yatish mélange les deux. | 388 lignes écartées (clés en double) ; taux de défauts 2,9 % contre 12 à 24 % avant : population différente des versions précédentes. |
| **JRuby** | Une partie des sources n'est pas sous `org/…` (ex. `src/builtin`, `lib/ruby`). | 44 à 64 fichiers par version sans clé, écartés. |
| **HBase** | Découpage en modules en 0.95 (même classe dans `hbase-server` et `hbase-it`/`hbase-common`). | 60 à 82 lignes en double écartées ; l'historique suit bien les déplacements de module (96 à 99 %). |
| Derby | Pas de tag Git (écarté avant extraction, voir `PROJETS.md`). | — |
| Herbold et al. | Archive sur Zenodo, inaccessible depuis l'environnement. | Non extrait ; à ajouter si l'archive est fournie. |

Autres points à garder en tête : les fichiers de test sont gardés comme dans le jeu de Yatish (7 à 43 % des lignes) ; les 20 métriques viennent de CK sur le source (calibrées sur Ant), pas de ckjm sur le bytecode comme PROMISE ; ic, cbm et mfa d'une classe qui a une classe parente prennent la médiane de calibration.

## Application des décisions du 21/12 (`DECISIONS.md`, commitées avant ces résultats)

- **Wicket : correspondance propre, versions gardées.** Avec la réécriture `wicket.*` → `org.apache.wicket.*` (anciens chemins `…/src/[main|test]/[java]/wicket/…` compris), 95,4 % des classes de 1.3.0-incubating-beta-1 et 100 % de 1.3.0-beta2 ont un historique Git (seuil fixé : 80 %). Wicket garde ses 3 versions.
- **Groovy : versions triées par date.** Ordre retenu : 1.6-beta-1 (02/05/2008), 1.5.7 (09/10/2008 16:52), 1.6-beta-2 (09/10/2008 17:27). **Problème qui reste :** 1.5.7 (branche de maintenance) et 1.6-beta-2 (tronc) sont sortis le même jour, à 35 minutes d'écart, sur deux branches différentes. La fenêtre Git de 1.6-beta-2 vaut donc 0 jour, et ses variables d'activité récente ne veulent rien dire. Je le signale sans trancher : on peut retirer 1.5.7 (Groovy n'aurait alors que 2 versions) ou garder l'ordre par date en sachant que la fenêtre de 1.6-beta-2 est vide.
- **Lucene 3.1 : gardée** — 70 fichiers défectueux parmi les 2 411 lignes gardées (seuil : 10).
- **Herbold et al. :** toujours pas récupéré (Zenodo inaccessible d'ici) ; en attente d'un téléchargement depuis une autre machine.

## Par version (après décisions)

| Projet | Version | Date | Fenêtre (j) | Fichiers | Sans clé | Doublons | Sans CK | Gardées | Tests | Taux bug | Historique Git | Arêtes imports | Isolées |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| activemq | 5.0.0 | 2007-12-04 | 722 | 1884 | 8 | 22 | 0 | 1854 | 0,340 | 0,157 | 0,913 | 5386 | 0,172 |
| activemq | 5.1.0 | 2008-05-01 | 149 | 1970 | 12 | 10 | 0 | 1948 | 0,344 | 0,079 | 0,922 | 5633 | 0,176 |
| activemq | 5.2.0 | 2009-06-30 | 425 | 2040 | 12 | 10 | 0 | 2018 | 0,350 | 0,108 | 0,928 | 5821 | 0,178 |
| activemq | 5.3.0 | 2009-10-23 | 115 | 2367 | 14 | 10 | 1 | 2342 | 0,369 | 0,110 | 0,944 | 6420 | 0,246 |
| activemq | 5.8.0 | 2013-02-06 | 1202 | 3420 | 14 | 14 | 1 | 3391 | 0,434 | 0,060 | 0,966 | 9354 | 0,311 |
| groovy | 1_6_BETA_1 | 2008-05-02 | 1709 | 820 | 17 | 0 | 7 | 796 | 0,221 | 0,087 | 1,000 | 1626 | 0,244 |
| groovy | 1_5_7 | 2008-10-09 | 160 | 756 | 16 | 0 | 1 | 739 | 0,233 | 0,035 | 1,000 | 1370 | 0,263 |
| groovy | 1_6_BETA_2 | 2008-10-09 | 0 | 883 | 17 | 0 | 16 | 850 | 0,206 | 0,089 | 1,000 | 1745 | 0,242 |
| hbase | 0.94.0 | 2012-05-01 | 1855 | 1055 | 2 | 0 | 11 | 1042 | 0,339 | 0,207 | 0,991 | 4609 | 0,088 |
| hbase | 0.95.0 | 2013-04-02 | 336 | 1653 | 1 | 82 | 10 | 1560 | 0,358 | 0,240 | 0,964 | 7689 | 0,079 |
| hbase | 0.95.2 | 2013-08-15 | 135 | 1814 | 0 | 60 | 9 | 1745 | 0,374 | 0,263 | 0,989 | 8879 | 0,081 |
| hive | 0.9.0 | 2012-04-24 | 1323 | 1326 | 0 | 0 | 12 | 1314 | 0,092 | 0,190 | 0,949 | 5612 | 0,148 |
| hive | 0.10.0 | 2012-12-12 | 231 | 1461 | 0 | 0 | 12 | 1449 | 0,105 | 0,121 | 0,960 | 6461 | 0,150 |
| hive | 0.12.0 | 2013-10-10 | 302 | 2526 | 0 | 0 | 20 | 2506 | 0,171 | 0,083 | 0,895 | 10801 | 0,174 |
| jruby | 1.1 | 2008-03-28 | 2391 | 730 | 0 | 0 | 2 | 728 | 0,127 | 0,119 | 1,000 | 3554 | 0,180 |
| jruby | 1.4.0 | 2009-10-30 | 581 | 976 | 44 | 0 | 5 | 927 | 0,094 | 0,194 | 1,000 | 5568 | 0,092 |
| jruby | 1.5.0 | 2010-05-11 | 193 | 1128 | 51 | 0 | 6 | 1071 | 0,093 | 0,074 | 1,000 | 6279 | 0,093 |
| jruby | 1.7.0.preview1 | 2012-05-18 | 737 | 1552 | 64 | 0 | 7 | 1481 | 0,073 | 0,055 | 0,972 | 9049 | 0,117 |
| lucene | 2.3.0 | 2008-01-20 | 2322 | 805 | 2 | 0 | 0 | 803 | 0,282 | 0,244 | 1,000 | 2504 | 0,197 |
| lucene | 2.9.0 | 2009-09-18 | 607 | 1368 | 2 | 0 | 1 | 1365 | 0,267 | 0,199 | 1,000 | 5170 | 0,179 |
| lucene | 3.0.0 | 2009-11-22 | 65 | 1337 | 2 | 0 | 1 | 1334 | 0,269 | 0,115 | 1,000 | 5231 | 0,178 |
| lucene | 3.1 | 2011-03-26 | 489 | 2803 | 2 | 388 | 2 | 2411 | 0,347 | 0,029 | 1,000 | 8800 | 0,170 |
| wicket | 1.3.0-incubating-beta-1 | 2007-04-16 | 936 | 1672 | 0 | 11 | 4 | 1657 | 0,286 | 0,061 | 0,954 | 5454 | 0,107 |
| wicket | 1.3.0-beta2 | 2007-06-25 | 71 | 1763 | 0 | 13 | 6 | 1744 | 0,292 | 0,074 | 1,000 | 5860 | 0,105 |
| wicket | 1.5.3 | 2011-11-09 | 1598 | 2578 | 9 | 24 | 8 | 2537 | 0,386 | 0,041 | 0,999 | 9067 | 0,115 |

Fichiers : `data_csv/<projet>/<projet>-<v>.csv` (clé, chemin, test, 20 métriques, bug), `data_csv/git2/`, `data_csv/cochange/`, `data_csv/graph/`, `extraction/<projet>.json`.

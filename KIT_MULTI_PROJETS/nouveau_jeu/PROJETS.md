# Point 3 : nouveau jeu de données jamais vu — liste des projets FIXÉE avant tout résultat

Fixée le 2026-12-21, avant toute extraction de variables et avant tout modèle (aucun modèle n'est entraîné sur ces
projets à ce stade, conformément à la consigne).

## Sources lues

- **Yatish et al., ICSE 2019** (« Mining Software Defects: Should We Consider Affected Releases? »), 32 versions de
  9 projets Apache/JIRA. Copie publique : `jira-defect-datasets.zip` du dépôt `awsm-research/Rnalytica`
  (commit `1931ca6`, 12/08/2020 ; SHA-256 de l'archive `528586cc…5bd7b5`), copiée telle quelle dans `yatish_raw/`.
  Unité : un **fichier** Java (colonne `File`, chemin dans le dépôt), 65 métriques Understand + métriques de processus ;
  labels `RealBug`/`RealBugCount` (version affectée la plus ancienne, approche « réaliste » de l'article) et
  `HeuBug`/`HeuBugCount` (heuristique des 6 mois). **Label retenu : `RealBug`** (celui que l'article recommande).
- **Herbold et al., EMSE 2022** (« Problems with SZZ and Features »), 398 versions de 38 projets Apache, labels
  IND-JLMIV+R (`release-level-data.tar.gz`, Zenodo 5675021). **Non récupéré** : Zenodo n'est pas accessible depuis
  l'environnement de travail. À ajouter plus tard avec la même règle si l'archive est fournie.

## Règle de sélection

Java ; au moins 3 versions ; un tag Git pour chaque version ; exclusion des 8 projets déjà utilisés (Ant, Camel,
Xalan, Xerces, POI, Synapse, Velocity, Log4j). Tags vérifiés par `git ls-remote` sur les miroirs GitHub officiels.

## Liste retenue (7 projets, 25 versions)

| Projet | Dépôt | Versions (tag) |
|---|---|---|
| ActiveMQ | apache/activemq | 5.0.0, 5.1.0, 5.2.0, 5.3.0, 5.8.0 (`activemq-<v>`) |
| Groovy | apache/groovy | 1.5.7, 1.6-beta-1, 1.6-beta-2 (`GROOVY_1_5_7`, `GROOVY_1_6_BETA_1`, `GROOVY_1_6_BETA_2`) |
| HBase | apache/hbase | 0.94.0, 0.95.0, 0.95.2 (`rel/<v>`) |
| Hive | apache/hive | 0.9.0, 0.10.0, 0.12.0 (`release-<v>`) |
| JRuby | jruby/jruby | 1.1, 1.4.0, 1.5.0, 1.7.0.preview1 (`<v>`) |
| Lucene | apache/lucene-solr | 2.3.0, 2.9.0, 3.0.0, 3.1 (`releases/lucene/<v>`, 3.1 : `releases/lucene-solr/3.1`) |
| Wicket | apache/wicket | 1.3.0-incubating-beta-1, 1.3.0-beta2, 1.5.3 (`wicket-<v>`) |

## Projets écartés (problèmes)

| Projet | Raison |
|---|---|
| Camel (2.9.0–2.11.0, 1.4.0) | déjà utilisé (PROMISE Camel). |
| Derby (10.2.1.6, 10.3.1.4, 10.5.1.1) | le miroir GitHub apache/derby n'a **aucun tag** (dépôt converti depuis SVN sans tags) : pas de tag Git par version. |

## Règles d'extraction et d'appariement (fixées avant extraction)

- Scripts existants, inchangés : CK au tag (`dashboard/ck_bridge.py` : `run_ck`, `raw_metrics`, `calibrate`),
  `classic_ml/git_features_v2.py` (variables Git et co-modification), `classic_ml/import_graph.py` (lecture des sources
  au tag). Seuls changent, par un script d'enveloppe (`extract.py`), la table des tags et la clé de classe.
- Clé de classe = nom qualifié déduit du chemin : partie du chemin à partir du premier dossier racine de paquet
  (`org`, `com`, `net`, `groovy`, `gls`, `javax`, `jline`), « / » remplacé par « . », sans « .java ». Le même calcul est
  appliqué au chemin de Yatish et aux chemins de l'historique Git : un fichier déplacé d'un module à un autre (ex. HBase
  0.95, découpage en modules) garde sa clé et son historique ; un **paquet renommé** change de clé (historique coupé :
  le nombre de classes concernées est rapporté).
- Classes internes : le jeu de Yatish est au niveau du fichier ; on garde la ligne CK de la classe de premier niveau
  dont le nom simple est celui du fichier ; les classes internes (`A$B`) ne sont pas fusionnées. Fichiers sans classe
  de ce nom (ex. `package-info.java`) : métriques manquantes, rapportés.
- Fichiers de test : gardés, comme dans le jeu de Yatish (leur part est rapportée).
- Clés en double dans une version (même nom qualifié dans deux modules, ex. Lucene `backwards/`) : lignes écartées et
  comptées.
- Aucun modèle sur ces projets. Sorties : `nouveau_jeu/data_csv/…` et `nouveau_jeu/EXTRACTION.md` (taux
  d'appariement par version, problèmes par projet).

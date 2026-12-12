# Étape 5 — hypothèses sur des sous-ensembles de projets réservés

Mêmes scores de test que `CONFIRMATION_TABLES.md` ; seul l'ensemble de projets change. Généré par `python confirm.py --subsets`.

| Projets | Hyp. | Comparaison | Métrique | Moyenne [IC 95 %] | p (bootstrap) | Projets > 0 | p (Wilcoxon) |
|---|---|---|---|---|---|---|---|
| six projets (protocole initial) (6) | H1 | ET / S+E+G vs LR / S | AP | -0,006 [-0,029 ; +0,016] | 0,536 | 3/6 | 0,844 |
| six projets (protocole initial) (6) | H2 | ET / S+E+G vs LR / S | R@20 % LOC | +0,003 [-0,013 ; +0,015] | 0,920 | 3/6 | 0,844 |
| six projets (protocole initial) (6) | H3a | ET / S+E+G vs ET / S | AP | +0,025 [+0,006 ; +0,044] | 0,012 | 5/6 | 0,312 |
| six projets (protocole initial) (6) | H3b | ET / S+E+G vs ET / S | R@20 % LOC | +0,030 [+0,013 ; +0,041] | 0,000 | 3/6 | 0,438 |
| six projets (protocole initial) (6) | H4 | Fusion vs ET / S+E+G | AP | +0,012 [-0,005 ; +0,031] | 0,165 | 4/6 | 0,844 |
| sans POI (POI 3.0 était la version de test de la première partie) (5) | H1 | ET / S+E+G vs LR / S | AP | +0,008 [-0,019 ; +0,032] | 0,582 | 3/5 | 0,812 |
| sans POI (POI 3.0 était la version de test de la première partie) (5) | H2 | ET / S+E+G vs LR / S | R@20 % LOC | +0,004 [-0,014 ; +0,019] | 0,743 | 3/5 | 0,812 |
| sans POI (POI 3.0 était la version de test de la première partie) (5) | H3a | ET / S+E+G vs ET / S | AP | +0,045 [+0,022 ; +0,067] | 0,000 | 5/5 | 0,062 |
| sans POI (POI 3.0 était la version de test de la première partie) (5) | H3b | ET / S+E+G vs ET / S | R@20 % LOC | +0,038 [+0,019 ; +0,052] | 0,000 | 3/5 | 0,312 |
| sans POI (POI 3.0 était la version de test de la première partie) (5) | H4 | Fusion vs ET / S+E+G | AP | +0,020 [+0,001 ; +0,041] | 0,034 | 4/5 | 0,438 |
| sans Xalan ni Log4j (plus de 90 % de classes défectueuses) (4) | H1 | ET / S+E+G vs LR / S | AP | -0,012 [-0,047 ; +0,021] | 0,470 | 1/4 | — |
| sans Xalan ni Log4j (plus de 90 % de classes défectueuses) (4) | H2 | ET / S+E+G vs LR / S | R@20 % LOC | +0,022 [-0,001 ; +0,037] | 0,057 | 3/4 | — |
| sans Xalan ni Log4j (plus de 90 % de classes défectueuses) (4) | H3a | ET / S+E+G vs ET / S | AP | +0,036 [+0,006 ; +0,065] | 0,017 | 3/4 | — |
| sans Xalan ni Log4j (plus de 90 % de classes défectueuses) (4) | H3b | ET / S+E+G vs ET / S | R@20 % LOC | +0,051 [+0,026 ; +0,066] | 0,000 | 3/4 | — |
| sans Xalan ni Log4j (plus de 90 % de classes défectueuses) (4) | H4 | Fusion vs ET / S+E+G | AP | +0,018 [-0,009 ; +0,046] | 0,178 | 2/4 | — |
| sans POI, Xalan ni Log4j (3) | H1 | ET / S+E+G vs LR / S | AP | +0,009 [-0,032 ; +0,051] | 0,706 | 1/3 | — |
| sans POI, Xalan ni Log4j (3) | H2 | ET / S+E+G vs LR / S | R@20 % LOC | +0,031 [+0,001 ; +0,053] | 0,045 | 3/3 | — |
| sans POI, Xalan ni Log4j (3) | H3a | ET / S+E+G vs ET / S | AP | +0,072 [+0,033 ; +0,107] | 0,000 | 3/3 | — |
| sans POI, Xalan ni Log4j (3) | H3b | ET / S+E+G vs ET / S | R@20 % LOC | +0,072 [+0,041 ; +0,092] | 0,000 | 3/3 | — |
| sans POI, Xalan ni Log4j (3) | H4 | Fusion vs ET / S+E+G | AP | +0,033 [-0,000 ; +0,066] | 0,051 | 2/3 | — |

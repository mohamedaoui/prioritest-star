# Étape 3c — Le graphe d'imports : GraphSAGE, descripteurs simples ou rien ? (11/12/2026)

Branche `etape3`. Fiche de remarques, §3 (« évolution du graphe »).

## Protocole (`graph_test.py`)

Mêmes classes que STAR (fenêtres strictes), mêmes partitions (Ant : 1.5 + 1.6 → 1.7 ; Camel : 1.4 → 1.6), 10 graines.
Quatre niveaux, comme le demande la fiche :

| Niveau | Classifieurs (LR, ExtraTrees) | Réseau |
|---|---|---|
| sans graphe | 20 métriques | A2 (TCN seul) |
| descripteurs simples | + degré entrant, degré sortant, classe isolée, moyenne des métriques des classes importées | — |
| GraphSAGE réel | — | A3 (TCN + GraphSAGE, configuration réglée sans le test) |
| graphe réordonné | mêmes descripteurs, calculés sur le graphe réordonné | A3 sur le graphe réordonné |

Le graphe réordonné garde **exactement** les degrés entrant et sortant de chaque classe (vérifié) ; seuls les liens
« qui importe qui » changent (65 % des arêtes déplacées). Si le graphe réel ne bat pas le graphe réordonné, le signal
vient de la connectivité (les degrés), pas du voisinage.

Tableaux complets : [`GRAPH_TEST_ANT.md`](GRAPH_TEST_ANT.md), [`GRAPH_TEST_CAMEL.md`](GRAPH_TEST_CAMEL.md).

## Résultats

| Comparaison | Ant : ΔAP (p) | Ant : ΔR@20 (p) | Camel : ΔAP (p) | Camel : ΔR@20 (p) |
|---|---|---|---|---|
| ExtraTrees + descripteurs vs sans graphe | −0,017 (0,12) | +0,029 (1,00) | **+0,069 (< 0,001)** | **+0,039 (0,014)** |
| ExtraTrees + descripteurs vs descripteurs réordonnés | −0,014 (0,08) | +0,010 (1,00) | **+0,045 (0,026)** | **+0,032 (0,028)** |
| LR + descripteurs vs sans graphe | −0,020 (0,050) | +0,000 (1,00) | +0,028 (0,33) | +0,047 (0,11) |
| A3 (GraphSAGE) vs A2 (sans graphe) | −0,011 (0,09) | −0,020 (0,60) | +0,025 (0,30) | −0,039 (0,17) |
| A3 vs A3 sur graphe réordonné | −0,005 (0,26) | −0,010 (0,78) | +0,034 (0,17) | +0,016 (1,00) |

## Lecture

1. **Sur Ant, le graphe n'apporte rien**, sous aucune forme (les descripteurs dégradent même légèrement la régression
   logistique, p = 0,05).
2. **Sur Camel, le voisinage réel porte un signal**, et ce sont les **descripteurs simples** qui le captent : avec
   ExtraTrees, ils améliorent l'AP, le rappel à 20 % des LOC et Popt, et ils battent les mêmes descripteurs calculés
   sur le graphe réordonné. Le gain ne vient donc pas seulement des degrés : la moyenne des métriques des classes
   importées compte.
3. **GraphSAGE ne capte pas ce signal** : A3 ne bat ni A2 ni sa version réordonnée, sur aucun projet. C'est cohérent
   avec la recommandation de la fiche (« tester les degrés et les statistiques de voisins avant une nouvelle branche
   GNN ») : pour la suite, **la vue relationnelle utilise des descripteurs**, pas GraphSAGE.
4. Comme le demande la fiche quand le voisinage réel aide, la co-modification a été testée (étape 3b) : sur Camel,
   elle améliore aussi la détection (ExtraTrees +0,050, RF +0,079 d'AP).

## Pour la suite

Le graphe d'imports a été reconstruit depuis Git pour **toutes** les classes (`classic_ml/import_graph.py` ; sur les
classes des fenêtres, il est identique au graphe du kit : 873 arêtes sur 873). La vue relationnelle de l'étape 4
utilise donc ces descripteurs pour toutes les classes, nouvelles comprises.

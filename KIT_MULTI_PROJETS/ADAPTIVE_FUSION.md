# Étape 4 — fusion adaptative à trois vues, contraste supervisé et alignement pondéré (11/12/2026)

Branche `etape3`. Fiche de remarques, §4. Script : `adaptive_fusion.py`. Tableaux complets :
[`ADAPTIVE_FUSION_ANT.md`](ADAPTIVE_FUSION_ANT.md), [`ADAPTIVE_FUSION_CAMEL.md`](ADAPTIVE_FUSION_CAMEL.md).

## Protocole

- **Population complète** (toutes les classes, nouvelles comprises), comme l'étape 3b : Ant 1.3–1.5 / 1.6 / test 1.7
  (745 classes, 166 défectueuses, 395 nouvelles) ; Camel 1.0–1.2 / 1.4 / test 1.6 (965 classes, 188 défectueuses).
- **Trois vues** par classe, issues des étapes 3a–3c :
  - S, statique : les 20 métriques ;
  - E, évolutive : variations entre versions et variables Git de base, avec un masque si la classe n'a ni version
    précédente ni historique Git ;
  - G, relationnelle : descripteurs du graphe d'imports reconstruit depuis Git (degrés, isolement, moyenne des
    métriques des classes importées), avec un masque si le source n'est pas retrouvé.
- Chaque vue passe par un petit MLP (→ 32 → 16).
- **Fusions comparées** à budget de réglage égal :
  - `concat` : concaténation ;
  - `mean` : moyenne des vues disponibles ;
  - `gate` : poids appris sans indicateurs ;
  - `adapt` : poids appris à partir des vues et d'indicateurs de qualité (nombre de versions, présence Git,
    degrés), avec un softmax masqué, ce qui donne un poids nul à une vue absente.
- **Pertes** :
  - BCE ;
  - BCE + λ1·SupCon (contraste supervisé, température τ) ;
  - BCE + λ1·SupCon + λ2·alignement des vues, avec des poids fixes, ou pondérés par α_v·α_u (détachés du gradient).
- λ1 ∈ {0,05 ; 0,1 ; 0,3}, τ ∈ {0,1 ; 0,5}, λ2 ∈ {0 ; 0,05 ; 0,1}. Les autres réglages sont pris dans une grille de
  8 combinaisons (taux d'apprentissage, régularisation, dropout) et le nombre d'époques va jusqu'à 300.
  Tout est choisi sur la validation (2 graines).
- **Évaluation** : test sur 10 graines, probabilité moyenne et écarts appariés (bootstrap, 2 000 tirages).
- **Références avec les mêmes entrées** : LR, ExtraTrees et Random Forest sur S + E + G concaténées.

## Résultats (test)

| Modèle | Ant AP | Ant R@20 % | Ant Popt | Camel AP | Camel R@20 % | Camel Popt |
|---|---|---|---|---|---|---|
| concat + BCE | 0,631 | 0,259 | 0,620 | 0,412 | 0,543 | 0,805 |
| mean + BCE | 0,626 | 0,265 | 0,620 | 0,418 | 0,585 | 0,817 |
| gate + BCE | 0,631 | 0,265 | 0,619 | 0,404 | 0,580 | 0,792 |
| adapt + BCE | 0,634 | 0,265 | 0,621 | 0,415 | 0,580 | 0,793 |
| adapt + SupCon | 0,639 | 0,271 | 0,622 | 0,411 | 0,585 | 0,791 |
| adapt + SupCon + alignement pondéré | **0,641** | 0,283 | 0,622 | 0,411 | 0,585 | 0,791 |
| LR (mêmes entrées) | 0,630 | 0,283 | 0,620 | 0,384 | **0,617** | 0,814 |
| ExtraTrees (mêmes entrées) | 0,619 | 0,283 | 0,627 | **0,521** | **0,617** | **0,832** |
| Random Forest (mêmes entrées) | 0,604 | **0,289** | **0,631** | 0,509 | 0,601 | **0,832** |

Variante choisie sur la validation :
- Ant : adapt + SupCon + alignement pondéré (λ1 = 0,3, τ = 0,5, λ2 = 0,1).
- Camel : mean + BCE.

L'alignement avec des poids fixes a toujours retenu λ2 = 0. Il est donc identique à adapt + SupCon.

## Ce que l'on peut conclure

1. **La fusion adaptative ne bat pas les fusions simples sur le test.** Aucun écart apparié n'est significatif en AP
   ni en rappel à 20 % des LOC, sur Ant comme sur Camel :
   - adapt contre gate : +0,003 (p = 0,36) et +0,010 (p = 0,12) ;
   - adapt contre mean : +0,009 (p = 0,31) et −0,003 (p = 0,80).

   Sur Ant, l'écart de validation entre adapt et concat était pourtant de +0,056. Il ne se retrouve pas sur le test
   (+0,003), ce qui montre la variance du choix sur une seule version de validation.
2. **SupCon et l'alignement n'apportent rien de mesurable** :
   - SupCon contre BCE : +0,005 (p = 0,44) sur Ant et −0,004 (p = 0,46) sur Camel ;
   - alignement pondéré contre fixe : +0,002 (p = 0,44) sur Ant ;
   - sur Camel, la validation a retenu λ2 = 0 pour les deux alignements.

   La pondération α_v·α_u est implémentée et testée, mais son effet n'est pas démontré.
3. **Face aux arbres avec les mêmes entrées, le réseau ne gagne pas** :
   - Ant : la meilleure fusion fait jeu égal avec ExtraTrees (+0,022 d'AP, p = 0,27) et Random Forest (+0,037,
     p = 0,11) ;
   - Camel : elle est nettement en dessous (−0,102 d'AP contre ExtraTrees, −0,091 contre Random Forest,
     p < 0,001). Elle ne bat que la régression logistique (+0,035, p = 0,007).
4. **Les vues comptent, différemment selon le projet** (adapt + BCE, graine 100, vue retirée au test) :
   - Ant : poids moyens S / E / G = 0,60 / 0,21 / 0,19. Sans la vue évolutive, l'AP tombe à 0,591 ; sans la vue
     relationnelle, elle reste à 0,631. Avec toutes les vues, la moyenne des 10 graines est de 0,634.
   - Camel : poids moyens 0,30 / 0,45 / 0,25. Sans la vue relationnelle, l'AP tombe à 0,356 ; sans la vue
     évolutive, elle est de 0,404. Avec toutes les vues, la moyenne est de 0,415.
   - Ces retraits ne portent que sur une graine : ce sont des ordres de grandeur, pas des tests.

   Ces constats concordent avec les étapes 3b et 3c : l'historique compte sur Ant, et le graphe sur Camel.
5. **Classes nouvelles** : leur AP reste autour de 0,29–0,30 sur Ant pour toutes les fusions comme pour les arbres. Le
   masquage des vues absentes ne règle donc pas le problème des classes sans historique.

## Décision pour l'étape 5

Le protocole de confirmation ([`PROTOCOLE_CONFIRMATION.md`](PROTOCOLE_CONFIRMATION.md)), fixé avant ces résultats,
retient pour la fusion la variante ayant la meilleure AP de validation moyenne sur Ant et Camel. Il s'agit
d'**adapt + SupCon + alignement pondéré**, dont λ1, τ, λ2 et les autres réglages sont refaits sur chaque projet
réservé. Le modèle tabulaire comparé est ExtraTrees sur les mêmes trois vues.

## Reproduire

```bash
python adaptive_fusion.py --project ant     # ~40 min sur 1 cœur
python adaptive_fusion.py --project camel   # ~45 min
```

Deux corrections de robustesse ont été nécessaires en cours de route :
- l'alignement n'est calculé que sur les paires de vues présentes toutes les deux, car le cosinus d'un vecteur nul
  donne un gradient NaN ;
- une époque dont le gradient n'est pas fini ne met pas les poids à jour, mais la prédiction est quand même
  enregistrée.

Les réglages déjà trouvés sont repris depuis `logs/fusion_<projet>_tuning_cache.json` après une interruption.

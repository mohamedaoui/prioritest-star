# Décisions sur le jeu de Yatish (retour du 21/12) — écrites et commitées AVANT tout nouveau résultat

Toujours aucun modèle sur ces projets.

1. **Groovy : versions triées par date de sortie, pas par numéro.** Date de sortie = date (committer) du commit pointé
   par le tag. En cas d'égalité de date, l'ordre des numéros départage. L'ordre obtenu est appliqué à l'extraction
   (fenêtres Git, versions précédentes) ; les fichiers de labels ne changent pas.
2. **Wicket : correspondance des anciens et nouveaux noms de paquets.** Dans l'historique Git, toute clé de classe
   `wicket.X` est réécrite en `org.apache.wicket.X` avant le calcul des variables Git et de la co-modification, pour
   relier l'historique d'avant et d'après le renommage. La correspondance est jugée **propre** si, pour chaque version
   d'avant le renommage (1.3.0-incubating-beta-1, 1.3.0-beta2), au moins 80 % des classes gardées ont un historique Git
   (contre 89 à 100 % sur les autres projets). Sinon, ces versions sont **retirées** et Wicket ne garde que 1.5.3 — il
   ne reste alors qu'une version, et Wicket sort du jeu (règle « au moins 3 versions »).
3. **Lucene 3.1 : gardée seulement si elle a au moins 10 défauts** (fichiers avec `RealBug` = 1 parmi les lignes
   gardées après appariement). Sinon elle est retirée, et Lucene garde 2.3.0, 2.9.0 et 3.0.0.
4. **Herbold et al.** : récupération de l'archive Zenodo depuis une autre machine (celle d'Ayman). Si elle n'est pas
   disponible, on s'en passe.
5. Le reste des règles de `PROJETS.md` est inchangé.

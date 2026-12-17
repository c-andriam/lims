# COA — réapprobation explicite des métadonnées

Nouvelle décision volontaire, et non migration automatique. Une
approbation scientifique courante et valide est exigée, avec graphe,
contributeurs, vérifications techniques et droits natifs inchangés.
Le responsable habilité et indépendant des contributeurs/vérificateurs
peut réexaminer les métadonnées si l'empreinte est ancienne, absente ou
différente. Une nouvelle décision est ajoutée avec date UTC actuelle,
motif obligatoire, acteur, empreinte actuelle et empreinte de la
décision précédente. La décision précédente reste intégralement
conservée. Le même responsable peut réexaminer ; la séparation
contributeur/vérificateur/approbateur reste obligatoire.
Le POST contrôle la révision scientifique, l'empreinte actuelle,
la décision précédente et le CSRF. Le doublon est refusé.
Aucun résultat scientifique, état de workflow ou PDF n'est modifié.

Les dossiers dépourvus de preuve scientifique valide ne sont pas
éligibles. Les anciens PDF restent historiques ; une nouvelle génération
est requise pour transmission. Aucun backfill, aucun traitement en masse.
La vérification humaine doit porter sur les champs et références actuels;
le formulaire ne constitue pas à lui seul un écran exhaustif de revue.
Le test natif simule une ancienne approbation dans un savepoint annulé,
contrôle l'historique, le rôle, le motif, le CSRF et le rejeu.
Le scénario publié et les modifications concurrentes restent à qualifier
spécifiquement. Les règles de reprise doivent être approuvées par le
laboratoire avant activation en production.

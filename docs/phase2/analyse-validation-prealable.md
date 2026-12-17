# Qualification — validation préalable du formulaire natif

Les recettes 53–55 n'ont pas trouvé le message de chronologie du header ;
l'import XLSX est passé. La cause exacte du défaut HTTP n'est pas encore
attestée. Le marqueur d'enregistrement est rendu explicite dans le
formulaire POST à action unique (indépendant du bouton submit). Le test
vérifie maintenant la requête de navigation POST et les deux marqueurs,
ainsi que les dates réellement envoyées, sans journaliser de jeton ni
de données réelles.

Le serveur valide les dates ISO strictes et les valeurs projetées avant
toute écriture, avec contrôle POST et droits d'édition des champs touchés.
La protection transactionnelle et la vérification après traitement natif
restent en place. Une date mal formée est rejetée, non convertie en vide.
Les messages de validation et les assertions de non-mutation sont
conservés. Le comportement des autres formulaires natifs n'est pas modifié.
Le test HTTP reste à confirmer.

Le référentiel de réactifs dynamique n'est pas livré par ce correctif :
il reste un lot distinct conformément à la décision d'extensibilité.
Aucun changement de production.

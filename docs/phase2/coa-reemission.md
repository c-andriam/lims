# COA — réémission après publication

SENAITE 2.6.0 : bika.lims.api.create crée l'objet AT, initialise ses
champs et appelle ARReport._renameAfterCreation. Celui-ci appelle
senaite.core.idserver.renameAfterCreation, puis manage_renameObject.
Le test précédent avait échoué sur Add portal content dans un
échantillon publié.

Pour un échantillon déjà publié seulement, une création ARReport
spécialisée utilise la même fabrique AT native et la même initialisation
que api.create, mais avec un identifiant définitif opaque unique
arreport-reissue-<uuid>. Elle ne demande donc pas le renommage.
L'identifiant interne diffère du format natif; le nom de fichier reste
calculé à partir du code échantillon. Pas de changement d'utilisateur,
de rôle, de workflow ou de permissions.

La voie spéciale exige POST/CSRF, contexte exact de l'échantillon
ou de son client, approbation scientifique courante et autorisation
republish. Ces conditions sont vérifiées avant rendu et création,
puis après initialisation. Les données PDF/HTML viennent du rendu
serveur et non du navigateur. Le savepoint commun annule toute
création en cas d'échec. Les anciennes pièces restent intactes.
Les rapports réémis ne sont accessibles au client qu'après publication
sélective avec preuve existante. Aucun SMTP dans la recette.

Les tests natifs ajoutés couvrent refus GET/CSRF, mauvais contexte,
vérificateur, dérive scientifique, génération après publication,
absence de modification des permissions, publication sélectionnée et
lecture de l'ancien PDF. Résultats à confirmer. Les réémissions depuis
les vues de listes globales ou de lots ne sont pas ouvertes par cette
voie spéciale; elles devront être étudiées après qualification du
périmètre échantillon/client. Aucune modification de la production.

# Rattachement stock — premier lot

Association explicite d'une fiche de matériel individuelle (une pièce
disponible ou en service) avec un Instrument natif, par UID. Le gestionnaire
de stock choisit un équipement accessible dans le formulaire de modification.
Le serveur vérifie le type, le droit View, l'unicité du lien et refuse
les modifications de lien hors de cette opération. Un rattachement
existant ne peut pas être supprimé ou remplacé par ce lot.

Le journal conserve les instantanés avant/après. Les événements
antérieurs au rattachement ne sont pas attribués à l'équipement.
Les mouvements ultérieurs restent liés au même UID. Un matériel
individuel ne peut pas être réapprovisionné ou porter plus d'une
pièce disponible/en service ; les modalités de remplacement devront
être validées par le laboratoire avant tout ajout d'une autre règle.

L'action Mouvements de stock sur l'équipement redirige vers le journal
existant filtré sur UID avec pagination. Les contrôles d'accès du stock
et de l'instrument restent applicables. L'onglet Fiche de vie conserve
les interventions natives ; il n'y a pas encore de fusion chronologique
des deux journaux. Aucun rapprochement automatique par nom ni série.

Tests purs : unicité, absence d'attribution rétroactive, immutabilité,
quantités et conservation du lien. Recette native : association,
mouvement et refus de suppression dans une transaction annulée.
Les tests navigateur de la nouvelle action et la persistance du lien
après restauration restent à compléter. Pas de modification production.

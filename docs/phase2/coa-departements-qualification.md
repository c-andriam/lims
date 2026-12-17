# COA — qualification des responsables de département

Correction de compatibilité SENAITE 2.6 : Department est Dexterity,
et expose getManager/getRawManager, non le getField Archetypes.
La collecte des métadonnées utilise cette API native. Une référence
de responsable présente mais non résolue est refusée.

La fixture ajoute un département, lié à la catégorie du service de
recette, avec un responsable distinct du signataire désigné et une
image GIF fictive. Le readback exige la résolution effective de ce
département, puis teste la modification de l'image du responsable
et le remplacement du responsable. Les changements sont annulés,
l'empreinte initiale doit être retrouvée. Refus de l'attachement
et du rendu définitif lors de la dérive d'image. Aucune donnée réelle.

La qualification du rendu graphique exact et la recette de ce lot
restent à confirmer. Aucun changement de schéma d'empreinte,
aucune migration, aucun changement en production.

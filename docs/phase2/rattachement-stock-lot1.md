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

## Lot 2 — caractéristiques natives dans le stock (N11–N12)

Les fiches de stock rattachées par UID à un Instrument présentent
ses caractéristiques natives actuelles en lecture seule : fabricant,
fournisseur, modèle, série, identifiant, méthodes compatibles et
emplacement. Un lien ouvre l'instrument et sa fiche de vie. Aucune
copie de ces valeurs dans le stock, aucune synchronisation automatique,
aucune modification de l'historique des mouvements. La projection
respecte l'accès au stock, View sur l'instrument, la permission de
lecture des champs et View sur chaque objet référencé. Un matériel non
rattaché ou un consommable ne présente pas ces informations. Les
champs historiques du stock conservent leur sens. La fonction métier
liée aux essais est représentée ici par les méthodes natives ; les
services précis et la fiche de vie unifiée restent à compléter.
Tests natifs ajoutés : lecture du modèle, série et identifiant, changement
visible sans duplication, refus externe et matériel non rattaché.
La qualification navigateur du rendu lié, les méthodes/références et
la persistance du rattachement restent à confirmer.

## Lot 3 — fiche de vie unifiée (N14)

Vue de consultation sur l'instrument accessible depuis la fiche de stock
rattachée. Elle présente les interventions natives et les opérations du
journal de stock attribuées au même UID. Tri décroissant par instant
d'enregistrement UTC, puis source et identifiant pour stabiliser les
égalités. Les dates d'intervention et de validité ne sont pas assimilées
à l'instant d'enregistrement. Les mouvements antérieurs au rattachement
restent exclus. Les deux journaux et leurs écrans détaillés sont conservés.
La vue exige l'accès au stock et à l'instrument, contrôle chaque objet
natif et ne propose aucune mutation. Pagination de 30 lignes ; le calcul
parcourt les historiques accessibles et doit être mesuré sur gros volumes.
Le test natif vérifie trois étalonnages et deux événements de stock,
le tri, les droits, le périmètre et l'absence de modification du stock.
Le rendu navigateur et la réception métier restent à qualifier.

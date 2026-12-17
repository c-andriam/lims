# Fiche de vie — lot 1

Nouvel onglet Fiche de vie sur Instrument. La vue rassemble les
interventions natives de maintenance (panne, entretien et autres),
étalonnage, certification et validation. Le moteur de listing natif
assure la recherche et la pagination. Le tri initial est la date
d'enregistrement décroissante, distincte de la date effective
d'intervention. Les dates de début et de fin/validité sont affichées.

Lecture uniquement. Le périmètre est l'enfant direct de l'instrument
courant, avec vérification View sur chaque objet et exclusion des
clients externes, y compris si un rôle interne est cumulé. Pas de
nouveau droit accordé. Les actions d'écriture du listing sont désactivées.
Les liens ouvrent les fiches natives suivant leurs propres permissions.

Installation neuve et mise à niveau 1016 vers 1017 utilisent la
même fonction idempotente de création des actions Instrument.
La désinstallation enlève l'action mais conserve les interventions.

La recette isolée contrôle six interventions de quatre types, le rendu
des données de ligne, le refus d'un autre instrument et d'un client
externe, et l'enregistrement de l'action. Le test est transactionnel.
Il reste à qualifier la pagination réelle dans Chromium, les dates
effectives et la matrice des profils internes.

Ce lot ne rassemble pas encore les mouvements de stock : il manque
un rattachement UID explicite du matériel inventorié à l'instrument.
Ne pas relier automatiquement les objets sur leur nom ou leur série.
Il ne constitue pas un audit immuable de toutes les modifications
d'une intervention native.

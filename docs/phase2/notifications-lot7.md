# Notifications — lot 7 : administration persistante de simulation

Vue locale au site accessible depuis Rappels pour Manager/LabManager,
avec exclusion des rôles externes via la politique d'audit existante.
GET en lecture sans création de stockage. POST avec authentification,
CSRF, champs autorisés, révision optimiste et motif obligatoire.
Historique avant/après, acteur de session et UTC. Pagination 30.
Aucun changement des droits natifs de SENAITE.

Configuration désactivée par défaut, route fixe qa_sink, aucune adresse
ni possibilité de basculer en production. Activation signifie seulement
une politique de simulation enregistrée. Aucun ordonnanceur ni worker
n'utilise automatiquement la configuration Plone; le cycle de
qualification reste sur sa base dédiée. Aucune transmission réelle.
Le choix des habilitations et des horaires reste à confirmer.

Tests purs, POST natif, refus analyste et route réelle, révision périmée,
rendu Chromium et restauration ajoutés. Résultats à confirmer.

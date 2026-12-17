# Rappels — lot 1 : tableau consultatif

Vue Rappels et échéances accessible depuis Inventaire. Elle réutilise les
seuils enregistrés, les certificats natifs et les dates de début des
étalonnages. Le calcul est effectué en lecture seule à la consultation.
Horizon d'affichage de 30 jours par défaut, sélectionnable (0/7/15/30/60/90).
Ce choix d'interface ne constitue pas une fréquence de notification approuvée.

Un équipement individuel déjà rattaché n'est pas traité comme un
consommable à recommander. Pour un matériel non rattaché, disponible et
en service sont comptés ensemble pour l'indicateur d'achat. À confirmer
avec le laboratoire. Aucun bon de commande n'est créé.
Le certificat retenu est celui dont la période a commencé et dont la
fin est la plus éloignée parmi les certificats visibles exploitables.
Les périodes futures ne couvrent pas aujourd'hui. Une absence de période
visible ne vaut pas conformité. Ce tableau ne remplace pas la règle
native de disponibilité de l'instrument. Les dates d'étalonnage affichées
sont des interventions planifiées, non des échéances déduites.

Les permissions de stock et View des instruments/interventions sont
conservées, clients externes refusés. Aucun SMTP, planificateur, nouvel
objet de rappel persistant ou modification de workflow.
Tests purs et scénario natif ajoutés ; qualification navigateur et
règles de notification, destinataires et échéances métier restent ouverts.

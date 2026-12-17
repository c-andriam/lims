# Notifications — lot 8 : projection de la politique enregistrée

La vue d'administration affiche la prochaine fenêtre de simulation,
ou l'instant présent si la fenêtre est ouverte. Calcul UTC+3 et
jours configurés. Si désactivée : aucune collecte. Lorsque active,
les rappels existants sont collectés sous l'identité du gestionnaire
courant et évalués à la date du prochain créneau, à l'horizon enregistré.
La sélection de catégories est appliquée par le moteur de planification.
Seules les 30 premières lignes sont affichées, avec le total.

La projection n'est pas une garantie du contenu futur : les stocks et
données sont ceux actuellement visibles. La file du worker dédié n'est
pas consultée; pas de déduplication contre les envois passés dans cette
projection. Aucun stockage, réservation, SMTP ou ordonnanceur.
La politique d'administration n'autorise aucun destinataire réel.

Tests purs de la prochaine fenêtre, test natif de projection des audits
et absence de mutation, accès refusé à l'analyste, rendu désactivé
Chromium. Résultats à confirmer. Le raccordement d'un service réel,
les destinataires et les règles de relance sont des décisions métier
à valider avant tout déploiement.

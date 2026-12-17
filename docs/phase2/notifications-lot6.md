# Notifications — lot 6 : cycle de planification de recette

Raccorde la politique, le registre persistant et le worker local de
qualification. Le cycle tick prend une horloge UTC explicite, des lignes
déjà collectées et autorisées pour le jour/horizon, la politique et
un port SMTP de recette. Il ne lit pas le site de production.

En dehors de la fenêtre ou en mode désactivé, aucune écriture.
Les candidats dédupliqués sont insérés dans une transaction unique.
Un candidat encore queued et toujours éligible peut être traité.
Une entrée en vol, en échec, incertaine ou terminée ne donne pas
lieu à une tentative automatique supplémentaire. Le worker
réserve durablement, puis communique au collecteur local fictif.
Un conflit de réservation ne doit pas déclencher de nouvel envoi.

Les deux scénarios natifs vérifient le cycle complet, les droits
de catégorie, le doublon, l'absence de mutation hors fenêtre,
la chaîne ZODB et l'absence de nouvelle tentative après un refus.
Ce sont des tests ajoutés, pas encore des résultats qualifiés.

Pas de service planifié installé, pas de persistance de politique
dans Plone, pas d'adresse réelle, pas de transport de production.
La couche d'administration, l'autorisation réelle des destinataires,
la collecte planifiée et le traitement opérationnel des échecs restent
à définir. La politique de relance est volontairement conservatoire.

# Notifications — lot 3 : transport SMTP de qualification

Le transport de recette n'accepte que la route qa_sink et une tentative
réservée. Connexion à 127.0.0.1 uniquement, port local fourni par le test.
Expéditeur et destinataire fixes sous example.invalid. Le message ne
contient que des identifiants opaques et un texte fictif. Aucun point
d'entrée HTTP, planificateur ou intégration au serveur SMTP de SENAITE.
Le module ne doit pas être utilisé pour un envoi de production.

MAIL/RCPT refusés avant DATA : échec certain, reprise possible.
Après le début de DATA, toute exception ou réponse non confirmée
est classée uncertain, y compris un refus DATA explicite (choix
conservatoire). Une réponse 250 confirme l'acceptation par le collecteur
fictif, pas la livraison à un destinataire. La fermeture de connexion
ne modifie pas une confirmation déjà acquise.

Le serveur de test est créé sur un port éphémère de boucle locale,
en mémoire, sans relais. Les tests traversent SMTP réel et la machine
d'états de la file : acceptation, refus avant DATA, perte de réponse
après DATA, réponse 451 et refus de route non fictive. Le test ne doit
jamais appeler un serveur SMTP extérieur. Il n'est pas encore un
worker transactionnel ni un système d'envoi planifié.

À qualifier : résultats CI, exécution Python 2.7 du transport,
réservation durable avant I/O, récupération après arrêt du worker,
paramètres et destinataires métier. Aucun envoi réel.

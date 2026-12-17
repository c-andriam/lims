# Notifications — lot 4 : worker transactionnel de qualification

Worker exclusivement dédié à une base ZODB de recette contenant une
racine explicite trimeta_qa_notification_queue, route qa_sink, transport
sur boucle locale. Aucun raccordement au site, ordonnanceur, processus
de production ou destinataire réel.

Chaque opération ouvre sa propre connexion et son gestionnaire de
transaction. La réservation est validée avant toute communication.
Le résultat est écrit dans une nouvelle transaction. Seule l'écriture
du résultat peut être rejouée en cas de conflit (trois essais), jamais
la communication SMTP. Une interruption entre réservation et résultat
laisse l'entrée in_flight; une opération explicite après constat de
l'arrêt du worker la classe uncertain, sans remise en file. Le jeton
de tentative doit correspondre. Aucun mécanisme de reprise automatique
des réservations orphelines.

La recette native exécute les tests SMTP et deux scénarios worker sur
MappingStorage : observation de la réservation depuis une connexion
indépendante par le collecteur SMTP, puis refus des doublons; et
réservation interrompue, refus de jeton erroné, classement incertain.
Les tests sont ajoutés au readback Python 2.7. Les résultats restent
à confirmer. Le worker de production, la politique de destinataires,
la planification et la gestion opérationnelle des incidents ne sont
pas activés. Aucun envoi réel.

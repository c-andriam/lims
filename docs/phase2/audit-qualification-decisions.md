# Audit — qualification étendue des décisions

Suite au correctif TAL qualifié par les exécutions 74 et 30, ajout de
contrôles HTTP de réalisation, refus d'auto-vérification, refus de
clôture prématurée, décision indépendante, rejet de la révision
périmée et verrouillage après clôture. La fixture contient un deuxième
audit clôturé et une action vérifiée, contrôlés après restauration.
Les tests Chromium ouvrent les rappels, registre, audit clôturé,
GANTT et décision d'efficacité. Les tests n'envoient aucun courriel.

La clôture et les écritures correctives modifient désormais explicitement
le même compteur de sérialisation. Le test de concurrence à deux
connexions reste à ajouter. La séparation des rôles reste provisoire.
Le script de restauration refuse explicitement une collision de nom
de conteneur ou de volume avant toute création de cible.
Résultats de cette extension en attente de CI. Aucun changement production.

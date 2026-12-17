# Audit et performance — lot 1

Registre local au site SENAITE, accessible depuis Inventaire.
Champs Q4–Q9 et Q11 du fichier des besoins : date, auditeur, audité,
observations, écarts, recommandations, prochain audit. Identifiant
généré côté serveur. La saisie des noms reste textuelle; l'acteur de
chaque écriture provient de la session et ne peut être fourni par le client.

Politique conservatoire à valider : lecture pour les rôles internes
Manager, LabManager, Analyst, Verifier, Publisher, LabClerk et StockManager;
écriture Manager et LabManager seulement. Clients externes et inspecteurs
exclus, y compris en cumul. L'accès est contrôlé sur chaque requête.
Pas de nouvelle permission globale ni de changement D16. Aucun effacement,
aucune clôture ni approbation électronique à ce stade.

POST, CSRF, révision globale, transaction et journal avant/après.
La création et les modifications conservent les versions précédentes
dans le journal applicatif; celui-ci n'est pas une preuve cryptographique
contre un administrateur de la base. Pagination de 30 lignes.
Le prochain audit peut rester vide, sinon il ne précède pas l'audit.

Tests purs, scénario de modification et refus de rôle dans le site fictif,
restauration d'une fiche et deux événements. Le rendu navigateur et la
matrice des droits restent à vérifier. Q10 (actions correctives, GANTT)
et rappels d'audit seront traités séparément. Aucun changement production.

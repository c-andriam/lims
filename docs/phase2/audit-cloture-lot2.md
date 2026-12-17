# Audit — vérification d'efficacité et clôture (lot 2)

Correction TAL du GANTT : le style complet est calculé côté serveur,
sans séparateur dans l'expression tal:attributes.

À 100 %, un autre gestionnaire (ni créateur ni dernier modificateur)
peut enregistrer une décision efficace/inefficace, avec justification
obligatoire. Une modification ultérieure invalide cette décision
courante mais conserve l'ancienne dans le journal. La décision est liée
à la révision contrôlée. Aucun droit supplémentaire pour l'analyste.

La clôture exige une justification et toutes les actions associées
réalisées et vérifiées efficaces. Un écart non vide exige au moins
une action. Un audit sans écart peut être clôturé sans action.
La clôture enregistre les références et révisions des actions, puis
verrouille l'audit et ses actions, y compris les nouvelles créations.
Pas de réouverture à ce stade. POST, CSRF et contrôle des deux
révisions. Le compteur action_epoch sur le registre d'audit force
un conflit ZODB avec une clôture simultanée; ce scénario concurrent
reste à qualifier. Ce choix est conservatoire et doit être approuvé
par le laboratoire, notamment si un seul gestionnaire est disponible.
Tests unitaires ajoutés; qualification HTTP et restauration des
décisions restent à compléter. Pas de signature électronique.

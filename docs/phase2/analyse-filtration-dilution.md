# Analyse — filtration/dilution (D41–D42) et validation visible

Deux champs facultatifs sont ajoutés : FiltrationDilutionDate et
FiltrationDilutionOperator. Ils réutilisent les fabriques existantes
(date civile, contact actif LabContact), la configuration de visibilité
native et les contrôles d'import XLSX. Section dédiée entre extraction
et HPLC. Les fiches existantes restent vides pour ces champs. Le choix
d'une opération groupée est provisoire, conforme aux deux rubriques
D41–D42 recensées ; pas d'ordre chronologique imposé sans règle métier.

La recette 53 échouait à trouver le message d'erreur de la date de fin.
Le gabarit affiche désormais l'erreur retournée explicitement, en texte
échappé et avec role alert. Le message de succès natif est différé
jusqu'à la validation chronologique ; aucune annonce de succès pour
une transaction annulée. La cause exacte de l'absence du message
doit encore être confirmée par la recette HTTP (le journal prouve
seulement que le texte était introuvable).

La recette Chromium ajoute les deux champs au classeur réel, vérifie
le rejet intégral de la ligne invalide, l'import valide et la relecture
après sauvegarde/restauration, avec un contact fictif. Les tests de
présentation attendent 44 champs, 8 sections et 18 lignes génériques.
Le catalogue français PO/MO est recompilé. Aucun nouveau droit, aucun
remplissage rétroactif, aucune intégration à l'empreinte scientifique
ni audit exhaustif des modifications dans ce lot. CI à confirmer.

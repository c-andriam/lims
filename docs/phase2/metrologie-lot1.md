# Métrologie — premier lot d'implémentation

Extension additive de l'interface native InstrumentCalibration : cinq
champs texte facultatifs, cible, mesure, unité et deux bornes. Les valeurs
décimales sont conservées sans arrondi. Aucun ancien étalonnage n'est
réécrit. Aucun nouveau type d'objet, aucune nouvelle permission et aucune
modification de la disponibilité des appareils.

Le moteur consultatif assess exige les limites et l'unité explicites.
Il distingue missing, pending, invalid, ok et nok. Les bornes inclusives
et la cible comprise entre les bornes sont des hypothèses de comparaison
pour qualification, non des règles de validation approuvées. Le calcul
n'écrit aucune décision et ne déclenche aucun workflow. Les champs
numériques invalides sont refusés lors de la validation de formulaire.
Les incohérences entre plusieurs champs restent à contrôler dans
l'interface de décision, qui n'est pas encore implémentée.

La fonction deadline prépare les rappels en fonction d'une échéance,
d'une date de référence et d'un horizon explicitement fourni. Aucun
planificateur ou envoi de notification n'est activé.

Les tests purs sont inscrits dans run_pure.py ; reste à vérifier le
chargement du schéma sur un objet InstrumentCalibration réel, les droits,
le rendu, les modifications concurrentes, la fiche de vie et la
persistance après restauration. Le statut calculé n'est pas encore
affiché sur les écrans. Aucun changement en production.

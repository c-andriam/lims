# Métrologie — lot 2 : affichage et recette native

Ajout d'un adaptateur de listing pour InstrumentCalibration : cinq
colonnes de mesures et une comparaison indicative. Les états natifs
restent inchangés, les colonnes ne sont ni éditables en ligne ni
indexées. La lecture vérifie View sur l'intervention.

La recette synthétique crée une balance et trois interventions
(conforme aux bornes, hors limites, mesure absente), contrôle le schéma
natif, la lecture après restauration, le lien UID et l'adaptateur
enregistré. Les données sont exclusivement fictives. Ce test ne couvre
pas encore l'affichage visuel Chromium du formulaire d'étalonnage,
les droits de modification par profil, une décision métrologique
signée ou les règles métier définitives. Aucun rappel SMTP ni changement
de disponibilité d'un instrument.

Résultats attendus, non certifiés avant la fin de la CI.

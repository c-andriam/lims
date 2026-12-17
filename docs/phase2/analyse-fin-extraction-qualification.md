# Analyse — qualification XLSX de la fin d'extraction

La non-régression 94 a échoué sur deux tests de présentation restés
à 41 champs et 16 lignes. Mise à jour des assertions : 42 champs
et 17 lignes, sans supprimer les contrôles d'ordre et d'unicité.

La recette Chromium exporte deux échantillons, modifie la première
ligne avec des dates valides et la seconde avec une fin antérieure
au début. L'import doit refuser le classeur entier, et la comparaison
des exports doit montrer qu'aucune ligne n'a changé. Une deuxième
tentative valide enregistre les deux dates de la première fiche,
avec les modifications de provenance déjà qualifiées. Le modèle
périmé reste refusé. Le readback et la restauration vérifient les
dates exactes et l'absence de date sur la deuxième fiche.

Les résultats CI restent à confirmer. Le formulaire natif individuel
et les autres voies d'écriture ne sont pas qualifiés par ce scénario.
Aucun changement de production.

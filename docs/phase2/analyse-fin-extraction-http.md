# Analyse — qualification HTTP de la chronologie d'extraction

La recette Chromium utilise les vrais widgets date de l'en-tête
SENAITE (ExtractionDate-date, ExtractionEndDate-date) et vérifie la
synchronisation de la valeur cachée avant soumission.

Après import XLSX valide, elle tente une date de fin antérieure au
début. Le message de validation doit apparaître et le prochain export
doit être identique au précédent. Une date de fin le jour du début
doit être acceptée sans changement des autres valeurs exportées.
Une dernière saisie rétablit la date de fin initiale, afin de conserver
les attentes du readback et de la restauration.

Ce scénario complète la validation du classeur, sans modifier les
règles métier ni les permissions. Il ne qualifie pas les autres voies
d'édition programmatiques ou les formulaires natifs alternatifs.
Le jeu de données est exclusivement synthétique. Résultats CI à
confirmer. Aucune mise en production.

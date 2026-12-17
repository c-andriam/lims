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

## Diagnostic des erreurs du formulaire natif

Les recettes 59 et 60 montrent que les marqueurs et les dates sont bien
transmis. Le rejet chronologique fonctionne, mais une saisie valide
produit quatorze alertes et la date reste inchangée. Le moteur natif
SENAITE 2.6.0 valide chaque champ soumis avant toute écriture.
La recette journalise désormais uniquement les identifiants des champs
refusés, sans valeurs, et la fiche indique à quel champ se rapporte
chaque erreur. Aucun validateur ni contrôle métier n'est neutralisé.
La cause exacte et la correction fonctionnelle restent à confirmer.

## Recette 62 — cause identifiée et correction du jeu synthétique

Les champs refusés sont AnalysisSheetNumber, CodeArticle, Contract,
DateReceived, Designation, EntryVoucher, PackagingCondition,
QuantityReceived, QuantityUnderAnalysis, ReceptionWeight, Receptionist,
SampleCondition, SupplierCustomerDetail et TechSampleWeight.
Le jeu synthétique créait des échantillons en contournant le formulaire
normal et omettait les champs Trimeta obligatoires. Il est désormais
renseigné avec des valeurs exclusivement fictives et les vocabulaires
existants. Pour DateReceived, les dates de prélèvement et de réception
sont distinctes, explicites, ordonnées et alignées à la minute pour éviter
une incompatibilité de précision du widget natif. La cause particulière
de ce champ reste à confirmer par la nouvelle recette.
Aucun changement du schéma, des droits, des validateurs ou du code
applicatif. L'assertion de persistance exacte est conservée.

## Résultat de la recette 65

Qualification Chromium réussie : rejet de la chronologie inversée,
enregistrement de la date de fin identique au début sans aucune autre
modification exportée, puis restauration de la date initiale. Les deux
POST valides ne produisent aucune erreur de validation. Le correctif
des données synthétiques est confirmé. La restauration intégrale reste
bloquée sur une vérification distincte de l'historique des réactifs.

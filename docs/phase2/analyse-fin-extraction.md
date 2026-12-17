# Analyse — date de fin d'extraction (D7)

Champ ExtractionEndDate facultatif dans Assurance Qualité / Extraction,
après ExtractionDate. Il réutilise la fabrique date_field (date sans heure)
et les traductions FR/EN. Aucun changement de la date AnalysisEnd.
Le header natif inclut automatiquement les nouveaux champs visibles.
L'export/import XLSX utilise le même schéma et conserve les permissions
existantes, les états autorisés et le contrôle de modèle périmé.

Règle provisoire : fin renseignée implique début renseigné ; fin >= début
en dates civiles, même journée autorisée. Une fin vide reste possible.
Le header vérifie les valeurs combinées après traitement natif, rollback
si erreur ; l'import vérifie toutes les valeurs projetées avant écriture.
Ces contrôles portent sur ces deux voies, pas sur tous les appels
programmatiques ou formulaires natifs alternatifs. Pas de journal de
modifications spécifique ni de changement des preuves COA dans ce lot.
Le choix de date sans heure et la règle doivent être confirmés par le métier.

Tests purs, déclaration et readback natif du champ et des dates ajoutés.
La recette HTTP et XLSX du champ, les droits spécifiques et la restauration
de valeurs renseignées restent à qualifier. Aucun remplissage rétroactif,
aucune modification de production.

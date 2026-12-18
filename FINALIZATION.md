# Registre de finalisation — Phase 2

Point de départ : bc5c783 (18 décembre 2026). Ce registre complète les
matrices existantes ; il ne remplace pas le cahier des charges original
ni la réception métier. Les statuts ci-dessous sont des états de suivi,
pas des résultats de tests nouveaux.

## Références

- [Matrice des besoins du laboratoire](docs/phase2/matrice-besoins-labo.md)
- [Matrice de réception actualisée](docs/phase2/reception-matrice-actualisee.md)
- [Extensibilité et périmètre](docs/phase2/principes-extensibilite-et-perimetre.md)
- [Association des lots et réactifs](docs/phase2/association-lots-reactifs.md)
- [Dates du stock et référentiel](docs/phase2/stock-acquisition-referentiel-reactifs.md)
- [Compléments COA](docs/phase2/coa-complement-informations.md)

## Finitions différables et critères de clôture

| ID | Sujet | Critère de clôture |
|---|---|---|
| FIN-001 | Pied de page COA | Pied de page commun, contacts dynamiques, statut et pagination sur chaque page des variantes FR/EN ; comparaison au spécimen. |
| FIN-002 | Téléphone et fax du laboratoire | Vérifier les accesseurs natifs BusinessPhone/BusinessFax et leur compatibilité avant correction ; tester valeurs absentes et renseignées. |
| FIN-003 | URL HTTPS | Vérifier le domaine de recette et la cible native des QR, sans contourner les droits d'accès. |
| FIN-004 | COA FR/EN | Requalifier les six PDF synthétiques, les codes graphiques, la pagination et les métadonnées ; préserver les PDF archivés. |
| FIN-005 | Inventaire | Recetter les variantes restantes, les anciennes fiches, les mouvements, imports/exports et la restauration ; conserver les preuves déjà obtenues. |
| FIN-006 | Matériels et métrologie | Recetter N11–N16 selon leur couverture réelle ; réutiliser Manufacturer/Model/Methods et les fiches natives ; confirmer le vocabulaire N13 et les rappels. |
| FIN-007 | Associations de lots | Recette 66 documentée réussie ; restent la concurrence spécifique, partitions/retests et le lien éventuel avec les empreintes scientifiques. |
| FIN-008 | Non-régression | Exécuter les suites applicatives et navigateur pertinentes ; enregistrer commit, identifiant de recette et résultat réel. |
| FIN-009 | Réception | Rapprocher les six interfaces avec le classeur original, les droits effectifs et les décisions métier ; aucune conformité globale présumée. |

Tous ces points restent ouverts jusqu'à preuve de clôture. Les contrôles
de sécurité, d'intégrité scientifique et de non-perte des données ne sont
jamais différables lorsqu'une modification les affecte.

## Implémentations et arbitrages à traiter avant clôture

- J32–J36 : vérifier la présence des cinq ratios natifs, obtenir les
  formules, unités, règles d'arrondi et de traitement des valeurs absentes,
  limites de détection et dénominateurs nuls approuvées. Ne pas inventer
  de formule.
- N11–N13 : identifier les écarts réels entre stock et instruments natifs
  avant ajout ; préserver les références historiques et éviter les doublons.
- N14–N16 : la matrice actualisée atteste déjà la fiche de vie, la
  métrologie et les rappels consultatifs sur données synthétiques.
  Identifier les écarts résiduels plutôt que réimplémenter le socle.
- D26–D29 : l'association dynamique, le formulaire individuel, la
  restauration et les refus après décision sont documentés comme réussis
  dans la recette 66 ; ne pas les considérer absents.
- Q4–Q11 : le registre audit, les actions/GANTT et les échéances ont une
  couverture synthétique documentée ; vérifier les écarts de réception.
- Les autres cellules I/V/N de la matrice doivent être confrontées aux
  sources actuelles et au paramétrage de recette avant modification.

## Règles de reprise

Travailler exclusivement sur recovery/phase2-wip. Vérifier HEAD et les
différences depuis la dernière reprise. Utiliser TODO(FIN-XXX) uniquement
dans le code concerné lorsque la finition est différée. Tester les
modifications avant commit/push, consigner les résultats réels et ne pas
affaiblir les tests existants. Aucun changement main ou production, aucune
activation SMTP réelle, aucun déploiement. En cas de formule métier
inconnue ou de recette inaccessible, consigner le blocage plutôt que
présenter une hypothèse comme validée.

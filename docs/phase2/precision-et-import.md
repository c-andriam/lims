# Phase 2 — Précision et importation

## A12 — Filtre du tableau de bord et présentation

Le 15 décembre 2026, avant correction, 1.00000000000000001 passait sous
un maximum de 1, une borne non numérique pouvait désactiver le filtre
et une limite <0.005 conservait le point en français. Les tests de
régression ont reproduit les trois défauts.

Les tris et filtres de vanilline utilisent désormais Decimal. Une borne
vide reste facultative. Une borne non vide invalide ne retourne aucune
ligne. Les résultats censurés restent exclus des comparaisons numériques.
Les valeurs limites conservent leur précision en français et en anglais.
Les essais ne modifient aucune mesure stockée. La règle actuelle d'arrondi
à deux décimales pour les mesures ordinaires reste à valider par le métier.

Exécution sur la branche d'intégration avec run_pure.py, 619 tests réussis.
Dans l'image SENAITE 2.6.0, 81 tests réussis sur test_dashboard,
test_dashboard_sorting, test_coa_precision_pure et test_worksheet_precision.
Ces suites se recouvrent. Elles ne couvrent pas le rendu final en navigateur.

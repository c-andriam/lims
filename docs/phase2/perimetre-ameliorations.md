# Phase 2 — inventaire des améliorations retrouvées

État au 17 décembre 2026, établi à partir de la branche
`recovery/phase2-wip` (86bc7eb avant rédaction), des documents
versionnés et de la qualification. Ce fichier est une reconstruction
du périmètre retrouvé, pas une nouvelle spécification approuvée.
Ne pas attribuer de références de demande non attestées.

## Sources et limites

- Le document original à la racine, `AMELIORATIONS SENAITE LIMS.docx`,
  décrit les demandes initiales D1–D14. Son texte a été relu : il ne
  comporte pas de liste distincte exhaustive de Phase 2.
- Les références A12 et D16 sont attestées par les documents Phase 2.
  La liste d'origine complète et les éventuelles autres références
  ne sont pas établies par les pièces retrouvées.
- Les dix documents existants dans ce dossier et le code de l'add-on
  constituent les preuves de présence, non un visa de réception.
- Le dernier scénario CI consolidé entièrement réussi au moment de
  cette rédaction est le nº 13, commit 7490e46. La non-régression nº 61
  est réussie sur 86bc7eb. La recette de sécurité plus récente reste
  à confirmer. Voir [recette-ci.md](recette-ci.md).

## Inventaire fonctionnel

Les identifiants P2-xx ci-dessous sont des repères de suivi créés dans
ce document ; ils ne remplacent pas les références historiques.

| Repère | Amélioration retrouvée | Code principal (relatif au paquet samplefields) | Qualification et limites |
|---|---|---|---|
| P2-01 (A12) | Tableau de bord : précision Decimal, tri et filtre vanilline, limites de détection FR/EN | dashboard/results.py, dashboard/view.py, result_precision.py | Tests documentés dans precision-et-import.md ; arrondi métier et rendu complet à confirmer |
| P2-02 | Saisie XLSX des fiches, individuelle ou par lot, champs protégés et modèle authentifié | browser/sample_excel.py, browser/sample_book.py, browser/sampleheader.py | Import de deux fiches validé CI nº 7 ; autres champs et rôles cibles à compléter |
| P2-03 | Import/export CSV des résultats, saisie sans soumission, contrôle des révisions | worksheet/csv_exchange.py, worksheet/csv_preview.py | Feuille classique validée CI nº 8 ; terrain et transposée à compléter en navigateur |
| P2-04 | Import/export XLSX des analyses, résultats, mesures répétées, unité, méthode, instrument, incertitude, remarques, visibilité et contact | worksheet/analysis_book.py, browser/sample_results.py, browser/resources/bulk_import.js | Résultats directs validés CI nº 8 ; contrôles natifs décrits dans qualification-integration.md ; toutes colonnes et types métier à qualifier |
| P2-05 | Affectation de l'analyste, contact laboratoire et compte workflow distincts | analyst_extender.py, analysts.py, browser/analyst.py, listings/analysts.py | Contrôles natifs d16-c08-analyst-endpoint.py documentés ; qualification des rôles réels à compléter |
| P2-06 | Répétitions, moyenne et sauvegarde automatique | repetitions.py, browser/repetition_autosave.py, browser/resources/repetition_queue.js | Scénarios natifs documentés ; interruption réseau et navigation à qualifier |
| P2-07 | Contrôles qualité en feuille : duplicatas, références, bornes et alertes NOK non bloquantes | worksheet/quality.py, worksheet/quality_view.py | Scénarios natifs documentés ; seuils réels et rendu à recetter |
| P2-08 (D16) | Séparation des responsabilités, capacités, périmètre et garde des transitions scientifiques | security/policy.py, security/resolver.py, security/guards.py, security/events.py, profiles/default/rolemap.xml | Cycle scientifique CI nº 10 réussi ; profils cumulés, clients distincts et révocation à compléter |
| P2-09 (D16) | Révisions scientifiques, empreintes, contributeurs, vérifications et approbation finale | security/ledger.py, security/revision.py, security/snapshot.py, browser/final_approval.py | CI nº 9 et 10 réussies ; historiques antérieurs et dépendances indirectes à examiner |
| P2-10 (D16) | Contre-analyses, retest/retract, filiation et précontrôle des graphes de calcul | security/replacement.py, security/lineage.py, security/submit.py | Scénarios natifs documentés dans qualification-integration.md ; séquences mixtes et remplacement d'une dépendance restent explicitement refusés |
| P2-11 | COA FR/EN, aperçus provisoires, PDF définitifs, pagination et stockage avec empreinte | coa/preview.py, coa/storage.py, coa/templates/coa_body.pt | CI nº 12 réussie pour quatre PDF ; signatures et identité laboratoire à recetter |
| P2-12 (D16) | Publication sélective, protection des rapports historiques, pièces jointes et accès client | coa/email.py, coa/download.py, coa/workflow.py | MIME et refus d'un lot altéré observés CI nº 14 ; sélection HTTP et nouveaux contrôles encore en qualification ; réémission et SMTP ouverts |
| P2-13 | Inventaire des consommables et matériels, seuils, emplacements, entrées, consommation, sorties, retours, rebut et inventaire physique | inventory.py, browser/inventory.py, browser/templates/inventory.pt | CI nº 3, 5, 6, 13 ; autres opérations et profils selon limites de stock-inventaire.md |
| P2-14 | Journal de stock détaillé, historique par article exact, avant/après et pagination | inventory.py, browser/inventory.py, browser/templates/inventory.pt | CI nº 5 et 13 ; chaîne de 60 événements restaurée |
| P2-15 | Échanges XLSX du stock, choix des mouvements et validation transactionnelle | browser/inventory.py, browser/sample_book.py | CI nº 5 ; variantes métier et tableurs cibles à compléter |
| P2-16 | Ergonomie, suggestions de champs libres, interface compacte et commandes d'échange | browser/resources/field_suggestions.js, browser/resources/bulk_import.js, browser/templates/sampleheader.pt | Contrôles Chromium et six largeurs documentés ; autres navigateurs et terrain à compléter |
| P2-17 | Sauvegarde et restauration MP02 avec contrôle de blobs, verrou et reprise | scripts/backup-core.sh, scripts/restore-core.sh, scripts/check-zodb-blobs.py (sous 2.6.0) | CI nº 13 réussie ; reprise COA historiques réels, site distant et panne physique non certifiés |
| P2-18 | Infrastructure de qualification autonome et non-régression | .github/workflows/trimeta-phase2-browser.yml, scripts/qualification/browser (sous 2.6.0) | Recettes CI synthétiques ; aucune autorisation de déploiement |

## Documents de référence

- [Précision et import](precision-et-import.md)
- [Saisie Excel des fiches](saisie-excel-fiches.md)
- [Import des tableaux d'analyses](import-tableaux-analyses.md)
- [Stock et inventaire](stock-inventaire.md)
- [Politique D16](D16-access-policy.md)
- [Revue de sécurité D16](D16-security-review.md)
- [Requalification D16](D16-requalification.md)
- [Qualification de l'intégration](qualification-integration.md)
- [Recette navigateur](recette-navigateur.md)
- [Recette CI](recette-ci.md)

## Réception

La présence du code, une recette réussie sur une fixture et la réception
métier sont trois états différents. Les 13 lots de suivi CI ne constituent
pas la liste contractuelle des améliorations. Il reste à rapprocher cette
matrice de la liste Phase 2 originale si elle est retrouvée, notamment pour
les éventuelles demandes absentes du dépôt, et à faire approuver le périmètre
final par le laboratoire. Ne pas déclarer la Phase 2 complète ou déployer
sur cette seule base.

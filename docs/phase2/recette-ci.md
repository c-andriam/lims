# Qualification CI de la Phase 2 — 17 décembre 2026

## Périmètre et références

La branche `recovery/phase2-wip` reprend le travail récupéré de Codex.
La qualification utilise exclusivement des données synthétiques sur
GitHub Actions, avec SENAITE 2.6.0, image épinglée par digest,
dépendances vérifiées, réseau Docker interne, comptes individuels
temporaires et navigateur Chromium/Playwright. Aucune donnée du
laboratoire ni connexion SMTP réelle. La branche main et le serveur
de production ne sont pas modifiés par cette qualification.

Le dernier scénario consolidé intégralement réussi est le commit
`7490e46e53693e62cc524516c9712e3a9582b766`. La recette nº 13 et
le contrôle de non-régression nº 57 sont terminés avec succès.
Les résultats d'un commit ne certifient pas les commits ultérieurs.

## Preuves vérifiées

| Contrôle | Exécution réussie | Périmètre |
|---|---|---|
| Non-régression générale | [57](https://github.com/c-andriam/lims/actions/runs/50064490396) | Tests purs, syntaxe, API natives, stockage et restauration |
| Historique et affichage | [3](https://github.com/c-andriam/lims/actions/runs/50055790423) | Sept vues, six largeurs, filtre exact, avant/après |
| Pagination et stock XLSX | [5](https://github.com/c-andriam/lims/actions/runs/50057943828) | 51 événements, séparation des codes voisins, import atomique, rejeu |
| Habilitations stock | [6](https://github.com/c-andriam/lims/actions/runs/50058572821) | Cinq profils, refus côté serveur, identité de l'acteur |
| Échange des fiches | [7](https://github.com/c-andriam/lims/actions/runs/50059249483) | Deux échantillons, provenance, UID, atomicité, modèle périmé |
| Échange des analyses | [8](https://github.com/c-andriam/lims/actions/runs/50059651034) | XLSX et CSV, résultats, révisions, refus des valeurs invalides |
| Persistance scientifique | [9](https://github.com/c-andriam/lims/actions/runs/50060376940) | ZODB, empreintes, affectation, contributeurs |
| Cycle scientifique | [10](https://github.com/c-andriam/lims/actions/runs/50061968787) | Soumission, vérification, approbation et publication natives |
| COA bilingues | [12](https://github.com/c-andriam/lims/actions/runs/50063636606) | Deux provisoires, deux définitifs, PDF réel, digest, pagination |
| Reprise consolidée | [13](https://github.com/c-andriam/lims/actions/runs/50064490466) | Archive MP02, volume neuf, vérification fonctionnelle et blob persistant |

### Résultat de restauration attendu et constaté

| Article | Disponible |
|---|---:|
| QA-ETH-001 | 11,5 L |
| PIP-001 | 1 pièce |
| QA-PAGE-001 | 11 L |
| QA-PAGE-0010 | 2 L |

Le journal comprend exactement 60 événements consécutifs. Chaque
enchaînement avant/après correspond à la fiche suivante de l'article.
Le dernier mouvement est la consommation de 1 L par qa_analyst.
Les résultats des deux analyses restent 1,75 et 2,50, affectés à WS-001,
avec les provenances Recette CI A et Recette CI B. Le blob de test
est relu octet pour octet. L'archive est vérifiée et l'empreinte
Data.fs est identique avant relecture. Le volume restauré est supprimé
après qualification, sans restauration sur le volume source.

## Reproduire la qualification

Utiliser le workflow `.github/workflows/trimeta-phase2-browser.yml`
depuis la branche de récupération, sur un runner GitHub hébergé.
Le workflow prépare une base vide, exécute les scénarios navigateur,
arrête proprement le service, sauvegarde et restaure avec les scripts
MP02, relit les données, teste le cycle scientifique et les PDF,
puis supprime les ressources temporaires. Les contrôles de restauration
sont dans `2.6.0/scripts/qualification/browser/test-ci-restore.sh` et
`check-ci-restored.py`. Les contrôles scientifiques et COA sont dans
`check-ci-readback.py`. Le workflow ne doit pas être exécuté sur un
hôte de production.

## Écarts ouverts / critères de réception

- Le scénario de publication sélective, pièces jointes MIME, accès
  client historique et refus du renvoi après dérive scientifique est
  ajouté par `5772763`, mais son résultat doit encore être vérifié
  dans la [recette nº 14](https://github.com/c-andriam/lims/actions/runs/50064991672).
- L'ajout de nouveaux ARReport après passage de l'échantillon à l'état
  published échoue avec la permission native Add portal content.
  Ne pas accorder cette permission de façon globale au Publisher et
  ne pas contourner les contrôles de séparation des responsabilités.
  Les rapports déjà générés avant publication ne sont pas réécrits.
- Les envois SMTP réels, la politique de destinataires et le comportement
  lors des échecs de livraison ne sont pas certifiés. L'assemblage MIME
  ne vaut pas confirmation de livraison.
- Le blob restauré est un contenu synthétique persistant, pas une
  certification de reprise de toutes les pièces jointes et archives COA
  de production.
- Les scénarios de terrain, cumuls de rôles, coupures réseau,
  concurrence/charge maximale, historique antérieur à la politique
  d'approbation, validation visuelle des signatures et données de
  laboratoire réelles restent à qualifier selon le périmètre métier.
- Le rapprochement exhaustif avec le cahier des charges et la
  réception métier doivent précéder toute décision de déploiement.
  Le passage des workflows CI ne constitue pas une autorisation
  de fusion vers main ou de mise en production.

Le présent document complète la recette historique du 16 décembre
2026 dans [recette-navigateur.md](recette-navigateur.md).

## Actualisation — recette consolidée 41

Au commit `990ff415a323199f7bc59a9dbf9ee9dee2b8a5bf`, les exécutions
[85](https://github.com/c-andriam/lims/actions/runs/50105355323) et
[41](https://github.com/c-andriam/lims/actions/runs/50105355269) sont réussies.
Le journal confirme notamment la réémission après publication, l'absence de
changement de permission native, les six scénarios de concurrence des audits,
la restauration étendue et la simulation complète des notifications.
Les écarts historiques ci-dessus doivent être lus à la lumière de cette
actualisation : réémission échantillon/client et accès client sélectionné
sont qualifiés sur fixture. Les limites et écarts actuels figurent dans
[la matrice de réception actualisée](reception-matrice-actualisee.md).
Aucune autorisation de déploiement.

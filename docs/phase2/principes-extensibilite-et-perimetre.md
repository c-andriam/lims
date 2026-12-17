# Phase 2 — périmètre et extensibilité

## Règle de développement

Instruction utilisateur du 17 décembre 2026 : conserver une architecture
souple, robuste et professionnelle permettant l'ajout de nouveaux éléments.
Les exigences attestées des cahiers des charges restent prioritaires.
Distinguer exigences explicites, interprétations métier et renforcements
techniques ; ne pas présenter les derniers comme des exigences d'origine.
Les extensions non demandées restent facultatives et soumises à validation
métier, sans bloquer la réception des besoins obligatoires.

## Rectification D26–D29

Le classeur complémentaire demande la date de fabrication pour l'éthanol
(D26), et la DLUO pour ACN, eau HPLC et IPA (D27–D29). Les quatre autres
dates du lot cdc5912 sont des compléments facultatifs, non des obligations
explicites du cahier des charges. Le champ D7 et le couple D41–D42 sont
explicites. Les champs d'assurance qualité doivent rester facultatifs.
Aucune modification rétroactive des anciennes fiches.

## Cible d'architecture évolutive (à développer et qualifier)

Réutiliser les objets natifs SENAITE lorsque leur modèle couvre le besoin.
Les quatre groupes de solvants actuellement déclarés dans le schéma sont
un socle, pas une liste exhaustive. Le futur référentiel de types de
réactifs, articles, lots, catégories, emplacements, fournisseurs, méthodes,
services et paramètres doit permettre des ajouts contrôlés depuis
l'interface, selon les habilitations. Ne pas créer un second référentiel
si un référentiel natif convient déjà.

Pour les données répétables, préférer des lignes structurées (type,
référence de lot, dates facultatives, provenance) à un nombre de colonnes
fixe par réactif. Conserver les identifiants stables, contrôler les
doublons, permettre la désactivation sans effacement des références
historiques. Les données de la fiche doivent être figées à la décision
pertinente, et une modification du référentiel ne doit pas changer les
données historiques, résultats ou COA déjà approuvés.

Les champs réellement spécifiques et leurs types restent contrôlés :
pas d'édition arbitraire du schéma de production ni d'exécution de code
depuis l'interface. Un éventuel configurateur de champs doit versionner
les définitions, valider types et contraintes, maîtriser visibilité,
droits, export/import et conséquences sur les preuves scientifiques.
Un ajout d'option ou d'article ne doit pas nécessiter de redéploiement.

Préserver les champs et exports existants durant toute transition.
Avant migration : inventaire, sauvegarde/restauration, plan de
compatibilité et vérification d'habilitations. Aucun backfill inventé.
Tests d'ajout d'un cinquième type fictif, de désactivation d'un type
référencé, de réutilisation de lots, d'export/import et de restauration,
de refus des utilisateurs non habilités, d'intégrité des anciennes
approbations. Ne pas qualifier cette cible avant réalisation des tests.
Ne pas retarder les exigences encore manquantes par sur-ingénierie.

## État

Le lot cdc5912 introduit des champs statiques pour quatre solvants ;
il ne réalise pas encore le référentiel extensible de réactifs.
Le présent document est une décision de conception et une correction
de périmètre, pas une livraison de cette fonctionnalité. Aucun changement
de code métier, de données, de permissions ni de production.

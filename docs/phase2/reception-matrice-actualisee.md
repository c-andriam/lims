# Phase 2 — rapprochement et plan de réception actualisés

Revue du 17 décembre 2026, référence technique **990ff415**.
Cette revue complète, sans effacer, la matrice historique
[matrice-besoins-labo.md](matrice-besoins-labo.md) et l'inventaire
[perimetre-ameliorations.md](perimetre-ameliorations.md).
Elle reprend les références de cellules du classeur dans cette matrice,
et les confronte aux sources actuelles. Le classeur original n'est pas
republie. La liste contractuelle distincte de Phase 2 reste à confirmer.
Ni les données ni les paramètres de production n'ont été inspectés.

## Preuves de qualification

- [Non-régression 85](https://github.com/c-andriam/lims/actions/runs/50105355323) : succès.
- [Recette consolidée 41](https://github.com/c-andriam/lims/actions/runs/50105355269) : succès.
  Le journal du job 154487757833 confirme explicitement la réémission
  d'un COA publié, les permissions natives inchangées, la publication
  sélective, le PDF historique intact, les six scénarios de concurrence
  audit/actions, le cycle SMTP fictif, la configuration HTTP et sa
  projection sans mutation. La restauration confirme les quatre articles,
  60 événements, empreintes scientifiques, blob fictif, métrologie,
  audits, actions, décisions de clôture, file et politique de simulation.
- La recette 39 a également réussi. Une recette passée ne vaut pas
  réception métier, ni certification de performance ou production.

## Matrice des six interfaces

P = présence attestée ; I = partiel ; V = à vérifier sur paramétrage ou
usage réel ; N = champ/fonction spécifique non retrouvé ; Q = scénario
synthétique qualifié. Q n'est pas une validation de toutes les variantes.
Les références ci-dessous sont relatives au paquet samplefields.

| Cellules | État | Constat actuel et critère de réception |
|---|---|---|
| A3 | I | D16 protège les décisions, pas toute la matrice secrétaire/technique/labo. Tester création, consultation, écriture et refus par rôle sur chaque écran. |
| A4–A8 | P | DateReceived native, SampleCode, Contract, EntryVoucher, SupplierCustomerDetail. Tester création et restitution. |
| A9–A10 | V | Client/Contact natifs ; ClientSampleID est utilisé comme lot, ne pas le confondre avec le code du client. Vérifier code client, téléphone, adresse. |
| A11–A15 | P | Designation, CodeArticle, QuantityUnderAnalysis, AnalysisSheetNumber, ReceptionTemperature. Confirmer unité et sens de chaque poids. |
| A16 | V | Choix d'analyses natif ; vérifier profils, catalogue de services et droits. |
| D3 | I | D16 et affectation analyste qualifiés dans des scénarios précis ; matrice d'accès complète ouverte. |
| D4–D6, D8 | P | AnalysisSheetNumber, AnalysisStart, ExtractionDate, ExtractionOperator. |
| D7 | N/V | Pas de champ de fin d'extraction dans qualitydata/extender.py ; vérifier absence d'équivalent natif/configuré avant ajout. |
| D9–D21 | P | 16 champs de date/conformité d'appareil, indépendants de la métrologie instrument. Vérifier définitions et critères. |
| D22–D25 | I | HPLCStandardCheckDate, HPLCStandardConformity, HPLCBlankCheck. Confirmer C4/C5 et allure générale distincte. |
| D26–D32 | I | EthanolLot, AcetonitrileLot, HPLCWaterLot, IsopropanolLot, SolventConformity, ColumnSerialNumber, LampSerialNumber. Dates de fabrication et DLUO de chaque lot non attestées ; concevoir traçabilité sans copier le stock à tort. |
| D33–D40 | I/V | Moisture* et WaterActivity* ; extrait sec et relations opérateurs/mesures à contrôler. |
| D41–D42 | N/V | Pas de date/opérateur dédié filtration/dilution dans qualitydata/extender.py ; confirmer s'il s'agit d'une ou deux opérations. |
| D43–D47 | V | Services natifs : glucovanilline, acides PHB/vanillique, PHB, vanilline ; contrôler mots-clés, unités, méthodes et valeurs. |
| D48–D51 | P | HPLCOperator, HPLCCount, HPLCDate, AnalysisEnd. |
| D52–D54 | Q | Décisions indépendantes liées au graphe scientifique ; recette 41. Confirmer rôles effectifs de laboratoire. |
| D55–D57 | I | TransmissionDate/Mode, journal natif, publication sélective et MIME ; livraison réelle, papier/tableau et acteur à recetter. |
| D58 | I/Q | Réémission qualifiée pour échantillon/client, historique PDF conservé. Chronologie métier 1–5 et réémission globale/lot non établies. |
| D59–D61 | I | NokRemarks ; module correctif d'audit distinct. Aucun lien structuré entre NOK de l'analyse et action d'audit attesté. Clarifier le besoin. |
| G3–G6 | I/V | Client et Contact natifs, isolement externe testé. Confirmer lecture interne, listes, fournisseur/client, téléphone et adresse. |
| J3–J4 | I/Q | D16 protège la publication ; vérifier profils de consultation et modifications de chaque écran. |
| J6–J16 | I | coa_body.pt : code, poids réception, dates, température, désignation, lot, client. Poids sous analyse distinct présent dans le schéma mais non rendu sous ce libellé ; vérifier fiche demande, PO, code article, code rapport et contact sur PDF FR/EN. |
| J18–J20 | P | Texture, Color, Aroma rendus par coa_body.pt. |
| J22–J30 | V | results.pt affiche dynamiquement analyses, résultat, méthode et unité ; présence de tous les services métier non attestée. |
| J32–J36 | V | Cinq ratios requis. Calculs configurés, unités, seuil de détection, valeur absente et division par zéro à recetter avec référence métier. Aucune formule ou règle d'arrondi nouvelle à imposer. |
| J38–J41 | I | Date et identité de validation et signataire distincts dans coa_body.pt ; vérifier titre exact, signatures réelles et mention de portée des résultats. |
| N3 | I | inventory.access limite aux gestionnaires/opérateurs ; audit.access a une liste plus large de lecteurs. Arbitrer « tout le monde » comme personnel interne habilité, jamais ouverture externe. |
| N4–N7 | P/Q | Nom, conditionnement, péremption, criticité. Stock synthétique et restauration qualifiés. |
| N8 | N/V | Date d'acquisition distincte absente de inventory.describe ; InstallationDate native ne signifie pas acquisition. |
| N9–N10 | P/I | supplier et lot, SerialNo natif ; ne pas confondre lot consommable et numéro d'équipement. |
| N11–N12 | I | Instrument natif Manufacturer/Model/Methods et lien UID stock. Fonction/marque/référence de stock à recetter sans dupliquer les objets natifs. |
| N13 | I | État stock Excellent à Non utilisable ; pas de conversion automatique en OK/acceptable/NOK sans arbitrage. |
| N14 | P/Q | Fiche de vie interventions natives (equipment_life.py), mouvement stock via lien UID (equipment_stock.py). Recetter un appareil réel, accès et navigation. |
| N15 | P/I/Q | Valeur cible/mesurée/unité/bornes (metrology_fields.py), OK/NOK consultatif, restauration qualifiée. Les dates de début planifiées et certificats ne constituent pas une prochaine date de vérification certifiée. |
| N16 | P/I/Q | Mouvements et quantités, seuils et rappels d'achat consultatifs, déduplication et SMTP fictif. Aucun achat ni notification réelle automatisés. |
| Q3 | I | Manager/LabManager écrivent ; profils internes listés lisent ; externes exclus. Valider la matrice métier. |
| Q4–Q9 | P/Q | Registre audit, observation/écart/recommandation, journal et restauration. |
| Q10 | P/Q | Actions, échéances, GANTT, preuves, vérification et clôture ; concurrence native qualifiée. Pas de réouverture et indépendance limitée au créateur et dernier modificateur. |
| Q11 | P/Q | Prochaine date et rappels consultatifs ; pas de rapprochement automatique avec l'audit suivant. |

## Plan d'exécution et critères de sortie

| Priorité | Lot | Livrable / critère |
|---|---|---|
| P0 | Sécurité de réémission et contenu COA | Recetter le périmètre global/lot et les champs COA liés au Sample : distinguer empreinte du graphe des analyses et preuve d'intégrité du PDF ; vérifier dérive des métadonnées éditables rendues et politique de gel/version. Ne pas changer l'approbation sans qualification de migration. |
| P1 | Champs d'analyse manquants | Vérifier d'abord les champs natifs ; fin extraction, filtration/dilution et contrôle chronologique. Intégrer droits, traduction, import/export et historique, pas seulement un widget. |
| P1 | Données de matériels | Date acquisition et identité équipement ; tests de compatibilité des anciennes fiches, mouvements, XLSX et restauration. Arbitrer vocabulaire état. |
| P1 | Réception COA | Vérifier chaque cellule J6–J41 et poids distincts, PO, méthodes, ratios et signataire sur données fictives représentatives puis modèle métier validé. |
| P1 | Habilitations | Matrice lecture/création/édition/action par interface, profils mixtes, accès direct et révocation, sans extension globale de permission. |
| P2 | Notifications | Destinataires, cadence, compte de service, collecte autorisée, transport réel, politique de relance et reprise ; activation uniquement sur approbation explicite. |
| P2 | Charge et sécurité | Mesurer latence/volumétrie sur fixture représentative, écriture concurrente HTTP, reprise après arrêt, audit des dépendances et secrets. Seuils d'acceptation à confirmer. |
| P2 | Réception finale | Baseline qualifiée, sauvegarde/restauration en environnement de recette distinct, scénario par rôle, arbitrage des écarts, procédure de retour arrière, approbation métier et technique. |

## Décision de livraison

Le socle est qualifié sur données synthétiques au commit 990ff415.
La Phase 2 ne peut pas être déclarée intégralement conforme.
Les points N/V/I nécessitent soit un développement, soit une vérification
du paramétrage réel, soit un arbitrage. Les hypothèses ne constituent
pas des décisions approuvées. Pas de taux global artificiel.
Aucune fusion main, aucune mise en production, aucun envoi réel.

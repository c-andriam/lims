# Matrice de rapprochement des besoins essentiels du laboratoire

Source métier : LOGICIEL LABO - BESOINS ESSENTIELS .xlsx, Feuil1.
Relecture du 17 décembre 2026, code comparé à 9c4a028.
Ce classeur ne numérote pas les phases. Les six interfaces et les
références de cellules ci-dessous reprennent son organisation.
La matrice complète le périmètre retrouvé dans perimetre-ameliorations.md ;
elle ne présume pas que toute demande du classeur relève de Phase 2.
Le fichier Excel original, non nécessaire au fonctionnement, n'est pas
copié dans ce dépôt.

Légende : **P** = présence attestée ; **I** = couverture partielle ;
**V** = configuration native ou conformité restant à vérifier ;
**N** = aucune implémentation spécifique retrouvée dans l'add-on.
P ne signifie pas réception métier. Les références de code sont relatives
au paquet senaite.trimeta.samplefields sous 2.6.0/addons.

## 1. Interface échantillon (A2:B16)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| A3 | Accès secrétaire, responsable technique, responsable labo | I | D16 couvre les décisions scientifiques, pas la matrice complète des écrans, créations et lectures par ces profils. |
| A4–A8 | Date de réception, code, contrat, BE, fournisseur/client | P | DateReceived native, extender.py : SampleCode, Contract, EntryVoucher, SupplierCustomerDetail. |
| A9–A10 | Code client, contact téléphone/adresse | V | ClientSampleID et Contact natifs ; vérifier restitution et droits de chaque profil. |
| A11–A15 | Produit, code article, poids sous analyse, fiche demande, température | P | extender.py : Designation, CodeArticle, QuantityUnderAnalysis, AnalysisSheetNumber, ReceptionTemperature. Correspondance produit/désignation à confirmer. |
| A16 | Choix des analyses | V | Mécanisme natif de demande d'analyses ; configuration des services du laboratoire à recetter. |

## 2. Interface analyse (D2:E61)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| D3 | Accès analyste, responsable technique, responsable labo | I | D16 et affectations analyste ; droits de tous les écrans et champs à vérifier. |
| D4–D6, D8 | Fiche demande, début d'analyse/extraction, opérateur extraction | P | extender.py et qualitydata/extender.py (AnalysisSheetNumber, AnalysisStart, ExtractionDate, ExtractionOperator). |
| D7 | Fin extraction | V | Aucun champ dédié dans l'extension Assurance Qualité relue ; vérifier configuration native. |
| D9–D21 | Dates et conformités extracteur, balance, dessiccateur, Smartcal, AWM, pipette | P | INSTRUMENT_CHECKS dans qualitydata/extender.py ; dates et conformités, distinctes de la métrologie par appareil. |
| D22–D25 | Dosage C4/C5, conformité, allure HPLC, blanc | I | HPLCStandardCheckDate/Conformity et HPLCBlankCheck ; équivalence C4/C5 et allure générale à confirmer. |
| D26–D32 | Lots/dates des solvants, conformité, colonne, lampe | I | Champs de lots, conformité et séries présents ; dates de fabrication/DLUO séparées par lot non attestées dans ces champs. |
| D33–D40 | TH, extrait sec, AW, opérateurs, nombres et dates | I | Moisture* et WaterActivity* ; résultats natifs, répétitions ; services extrait sec et champs combinés à contrôler. |
| D41–D42 | Date et opérateur filtration/dilution | V | Champs dédiés non retrouvés dans qualitydata/extender.py. |
| D43–D47 | Résultats glucovanilline, acides PHB/vanillique, PHB, vanilline | V | Résultats natifs et tableau de bord ; vérifier services, méthodes et unités de la configuration réelle. |
| D48–D51 | Opérateur, nombre et date HPLC, fin d'analyse | P | HPLCOperator, HPLCCount, HPLCDate, AnalysisEnd. |
| D52–D54 | Résultats validés, validation technique et signataire final | P | D16 : security/ledger.py, browser/final_approval.py ; vérification CI nº 10. |
| D55–D57 | Date, auteur et mode transmission | I | TransmissionDate/Mode, coa/email.py et historique natif ; livraison effective et acteur/mode papier/tableau à recetter. |
| D58 | Version de rapport, chronologie 1 à 5 | I | Révision scientifique et ARReport historisés ; numérotation métier 1 à 5 non établie ; réémission à résoudre. |
| D59–D61 | Remarques, détail analyse, action corrective NOK | I | NokRemarks et remarques des analyses ; type/détail et suivi structuré des actions à confirmer. |

## 3. Interface client (G2:H6)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| G3 | Accès tout le monde | I | Interpréter comme utilisateurs internes habilités, à confirmer. Ne jamais exposer les clients externes entre eux. |
| G4–G6 | Rappel liste clients, fournisseur/client, téléphone/adresse | V | Client et Contact natifs ; vérifier traitement des fournisseurs, listes et visibilité par profil. |

## 4. Interface COA (J2:L41)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| J3–J4 | Modification responsables technique/labo ; visualisation + analyste | I | D16 sépare vérification, approbation et publication ; vérifier matrice demandée sans assimiler modification d'un PDF à une décision scientifique. |
| J6–J16 | Code rapport, fiche demande, codes échantillon, poids sous analyse, contact, PO, produit, code article, début analyse, température | I | coa/templates/coa_body.pt, extender.py et champs natifs ; contrôler tous les champs sur un PDF réel. PO et poids sous analyse ne doivent pas être confondus avec contrat et poids réception. |
| J18–J20 | Texture, couleur, arôme | P | Sections organoleptiques du COA Trimeta. |
| J22–J30 | Résultats physico-chimiques avec unités et méthodes (TH, AW, densité, distribution, glucovanilline, acides, PHB, vanilline) | V | coa/templates/results.pt rend dynamiquement résultat, unité, méthode. Vérifier que les services et méthodes existent et que tous les résultats requis sont rendus. |
| J32–J36 | Cinq ratios du rapport DGGCRF note 2003-61 | V | Aucun calcul dédié attesté par le contrôle du gabarit ; examiner les calculs natifs configurés, notamment la division par zéro. Ne pas inventer une règle analytique. |
| J38–J41 | Date, nom et titre du validateur, mention de portée des résultats | I | Traçabilité et signataire D16 ; vérifier titre, mention exacte et modèle métier complet FR/EN. |

## 5. Interface matériels (N2:O16)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| N3 | Accès tout le monde | I | browser/inventory.py limite consultation aux profils de stock/analyste ; faire arbitrer la lecture par tout le personnel interne, pas par les clients. |
| N4–N7 | Nom matériel/consommable, conditionnement, DLUO, criticité | P | inventory.py et browser/inventory.py ; code, nom, pack, expiry, level. |
| N8 | Date acquisition | V | La date du mouvement de création n'est pas la date d'acquisition ; champ dédié non établi dans le registre. |
| N9–N10 | Fournisseur, numéro série | P | supplier et lot/série ; vérifier distinction du numéro de série d'un équipement natif. |
| N11–N12 | Marque/référence et fonction liée aux essais | I | Informations d'instrument natives à examiner ; pas de preuve d'un lien métier structuré dans le registre stock. |
| N13 | État OK/acceptable/NOK | I | Vocabulaire actuel Excellent à Non utilisable ; mapping métier à faire confirmer, pas de changement de sens silencieux. |
| N14 | Fiche de vie : date, mouvement, entretien, intervention, panne, état | I | Historique stock avant/après et historiques natifs Repair/Preventive, equipment_history.py ; pas de preuve d'une fiche de vie unifiée avec lien stable au registre stock. |
| N15 | Étalonnage/vérification métrologique par appareil : date, cible, mesurée, OK/NOK, rappel | V | Champs de conformité sur échantillons présents ; ils ne constituent pas une fiche métrologique par appareil. Examiner les objets natifs de calibration et les rappels avant de développer. |
| N16 | Entrée/sortie/restant datés, rappel achat | I | Stock qualifié CI nº 13 (60 mouvements, quatre articles), seuil bas/rupture présents ; aucun rappel d'achat automatique établi. |

## 6. Interface audit et performance (Q2:R11)

| Cellules | Besoin | État | Preuve ou écart |
|---|---|---|---|
| Q3 | Accès tout le monde | V | Politique de lecture/écriture interne à définir pour cette interface ; accès externe exclu par défaut. |
| Q4–Q6 | Date, auditeur, audité | N | Aucun module métier Audit et performance retrouvé dans l'arbre de l'add-on. |
| Q7–Q9 | Observation, écart, recommandation | N | Les scripts d'audit technique ne remplacent pas ces fiches métier. |
| Q10 | Action corrective, GANTT | N | NokRemarks est une remarque liée à l'échantillon, pas un suivi d'actions avec calendrier. |
| Q11 | Date prochain audit | N | Aucun échéancier métier dédié retrouvé. |

## Travaux et décisions

1. Priorité : corriger la lecture des COA publiés par le client autorisé
   sans ouvrir les droits des autres clients. La recette nº 17
   (50066570481) confirme POST/CSRF, refus des sélections invalides,
   MIME, publication et republication ; échoue sur l'accès propriétaire.
2. Examiner la métrologie native et le lien matériel/stock avant d'ajouter
   des objets ou champs redondants. Définir précisément les rappels
   d'achat et de vérification.
3. Concevoir le module audit/performance à partir de Q4–Q11 ; définir
   les droits de modification et le cycle des actions avec le métier.
4. Recetter les champs et services des interfaces 1–4, les ratios et
   les accès par profil, en conservant les décisions scientifiques D16.
5. Faire confirmer l'attribution des écarts aux phases et la réception
   par le laboratoire. Ne pas déduire un taux de conformité global à
   partir des seuls contrôles CI.

La source est une liste de besoins essentiels, pas une spécification
détaillée de la gestion des audits, des seuils métrologiques ou des
destinataires de notifications. Aucun choix de politique métier non
attesté n'est réputé validé.

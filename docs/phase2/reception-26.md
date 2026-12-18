# Réception des améliorations Trimeta sur SENAITE 2.6

Revue du 18 décembre 2026. Référence initiale 71b5cd0, complément A9 et J9
sur la branche de recette. Ce relevé complète la matrice du 17 décembre.
Il couvre les 14 groupes du Word et les lignes renseignées des six interfaces
de Feuil1 du classeur des besoins essentiels. Le classeur ne sépare pas
lui-même les phases. Les codes D1 à D14 du Word et les cellules D de Feuil1
sont deux numérotations différentes.

## Phase 1 · AMELIORATIONS SENAITE LIMS.docx

Les chemins de code sont relatifs au paquet senaite.trimeta.samplefields.
Chaque contrôle décrit le résultat à obtenir pour la réception métier.
La présence du code ne vaut pas signature du laboratoire.

| Demande | Implémentation repérée | Contrôle de réception |
|---|---|---|
| D1 | extender.py, suggestions.py | Refuser une réception incomplète. Relire les quinze champs obligatoires et distinguer les poids. |
| D2 | extender.py, schema_modifier.py | Exiger fiche et date de réception. Vérifier les préparateurs multiples et l’absence de référence redondante. |
| D3 | qualitydata/extender.py, browser/sampleheader.py | Sélectionner les rubriques facultatives dans la configuration, enregistrer une fiche partielle et une fiche NOK. |
| D4 | listings/samples.py | Comparer code interne et lot dans les différents états et exports. |
| D5 | coa/templates, coa/metadata.py | Comparer un certificat définitif FR et EN avec le spécimen signé, ses dates, ses responsables et ses coordonnées autorisées. |
| D6 | browser/equipment_life.py | Retrouver une panne et un entretien du même appareil sans mélange des historiques. |
| D7 | analysts.py, analyst_extender.py | Réouvrir une analyse affectée à un contact du laboratoire sans compte applicatif. |
| D8 | worksheet/views.py, worksheet/printview.py | Vérifier la correspondance entre position, code de l’échantillon et mesure. |
| D9 | repetitions.py, browser/repetitions.py | Reproduire une moyenne de deux mesures puis de trois, y compris une valeur nulle. |
| D10 | coa/filename.py | Vérifier le nom PDF issu du code et le repli sur un ancien échantillon. |
| D11 | coa/download.py, coa/storage.py | Télécharger cinq certificats ensemble. Comparer les cinq contenus, codes et résultats à leurs cinq sources. |
| D12 | dashboard/ | Vérifier les vingt colonnes, six filtres, le tri et la pagination sur le catalogue cible. |
| D13 | worksheet/csv_exchange.py, worksheet/export.py | Relire les exports classique et transposé, contrôler positions, décimales et échantillons non modifiés. |
| D14 | listings/reports.py, report_indexer.py | Rechercher puis exporter un rapport par code et par lot, y compris un rapport historique. |

## Phase 2 · LOGICIEL LABO - BESOINS ESSENTIELS.xlsx

| Feuil1 | Correspondance dans la version de recette | Limite ou essai sur site |
|---|---|---|
| A3 | Permissions natives et contrôles serveur | Tester le secrétariat, le responsable technique et le responsable du laboratoire, y compris refus d’écriture. |
| A4–A8 | DateReceived, SampleCode, Contract, EntryVoucher, SupplierCustomerDetail | Comparer les valeurs au bon de réception. |
| A9 | ClientAssignedSampleCode, facultatif | Le lot reste ClientSampleID. Aucune copie depuis le lot. |
| A10–A16 | Client et contact natifs, Designation, CodeArticle, QuantityUnderAnalysis, AnalysisSheetNumber, ReceptionTemperature, services natifs | Vérifier contact, adresse, téléphone, grammes et analyses proposées. |
| D3 | Affectations et permissions scientifiques | Tester les trois profils sur saisie, validation et refus. |
| D4–D8 | AnalysisSheetNumber, AnalysisStart, ExtractionDate, ExtractionEndDate, ExtractionOperator | Contrôler la chronologie et la relecture de l’opérateur. |
| D9–D21 | Contrôles extracteur, balance, poids, dessiccateur, Smartcal, AW et pipettes | Vérifier les dates, OK et NOK dans chaque section. |
| D22–D25 | C4C5AssayDate, C4C5Conformity, HPLCGeneralCheck, HPLCBlankCheck | Distinguer le standard HPLC du C4/C5. |
| D26–D32 | Lots ETH, ACN, eau et IPA, dates, conformité solvants, numéros colonne et lampe | Vérifier la preuve du lot et la conservation de ses valeurs après modification du stock. |
| D33–D40 | Résultats natifs, opérateurs, nombres et dates TH et AW | Vérifier l’extrait sec, la convention de comptage TH/ES et les unités du catalogue. |
| D41–D42 | FiltrationDilutionDate et FiltrationDilutionOperator | Étape commune à vérifier sur la procédure du laboratoire. |
| D43–D47 | Services scientifiques natifs | Comparer glucovanilline, acide PHB, acide vanillique, PHB et vanilline aux méthodes du laboratoire. |
| D48–D51 | HPLCOperator, HPLCCount, HPLCDate, AnalysisEnd | Comparer le nombre de dosages et la fin d’analyse. |
| D52–D54 | Décisions scientifiques et signataire | Rejouer la séparation des responsabilités avec les titulaires et suppléants. |
| D55–D57 | TransmissionDate, TransmissionOperator, TransmissionMode | Une déclaration de transmission ne prouve pas la réception du rapport. |
| D58 | Éditions et version déclarée de 1 à 5 | V5 conservée, nouvelle édition bloquée dans les deux langues. Les anciens rapports ne sont pas renumérotés. |
| D59–D61 | AnalysisRemarkType, AnalysisRemarkDetail, NokRemarks | Vérifier le détail et l’action associée à une non-conformité. |
| G3–G6 | Fiches natives client, fournisseur et contact | Confirmer lecture interne et isolement entre clients. |
| J3–J4 | Consultation et approbation des certificats | Tester analyste en lecture et responsables selon leur mandat, y compris URL directe. |
| J5–J8 | Référence, fiche et code interne | Vérifier la convention de référence du rapport, distincte du numéro de fiche. |
| J9 | Code attribué par le client sur le COA FR et EN | Contrôler la séparation du lot et le refus d’utiliser une approbation devenue obsolète. |
| J10–J16 | Quantité analysée, contact, commande, produit, article, début et température | Comparer au dossier source, y compris une commande absente. |
| J17–J20 | Texture, couleur et arôme | Relire le texte libre dans les deux langues. |
| J21–J30 | Tableau de résultats natifs | Confirmer TH, AW, densité, distribution et cinq dosages avec méthodes et unités. |
| J31–J36 | Cinq ratios, coa/ratios.py | Vérifier les mots-clés, dépendances, arrondis, seuils et résultats sur le catalogue actif selon ratios-analytiques.md. |
| J38–J41 | Date, validateur, titre et portée du rapport | Faire accepter les deux documents définitifs signés. J37 est vide dans le classeur. |
| N3 | Consultation des quantités et alertes pour LabClerk, Verifier et Publisher | Refuser les opérations, modèles Excel, historiques et liens réactifs à ces seuls profils. Les comptes externes, même mixtes, restent exclus. |
| N4–N10 | Article, conditionnement, DLUO, criticité, acquisition, fournisseur, lot ou série | Vérifier une ancienne fiche et le lien à un instrument. |
| N11–N13 | Marque, référence, spécificité, usage, état | Un matériel NOK ne doit pas sortir, y compris par import. |
| N14–N16 | Fiche de vie, valeurs métrologiques, prochaine vérification, mouvements et rappels | Contrôler les échéances et seuils sur site. Les rappels à l’écran sont distincts du transport de courrier simulé. |
| Q3 | Lecture interne selon le rôle et gestion réservée | Refuser un compte externe, vérifier les rôles mixtes. |
| Q4–Q9 | Date, auditeur, audité, observation, écart et recommandation | Créer, relire, modifier et comparer le journal. |
| Q10–Q11 | Plan correctif, Gantt et prochaine échéance | Vérifier affectation, avancement, preuve, clôture et rappel. |

## Conditions de réception

Utiliser une copie isolée et conserver la référence de code, le rôle testé,
le résultat attendu, le résultat observé et la preuve pour chaque écart.
Vérifier les dossiers historiques après restauration. Ne jamais déduire
l’acceptation métier du seul résultat des tests automatisés. Les exigences
de rappel N15, N16 et Q11 ne précisent pas de canal SMTP. Aucun envoi
réel ne fait partie de cette recette.

# D16 — Revue de sécurité et de qualification du 7 décembre 2026

**Verdict du jalon : NON VALIDÉ.** Quatre défauts du périmètre scientifique ont reçu un correctif local testé. La décision porte sur le parcours complet demandé : les abonnés restent temporaires, la provenance automatique et la publication multicanal restent ouvertes. La régression connue Q16 de la référence Phase 1 empêche également de proposer ce travail comme version entièrement qualifiée.

## Référence et environnement

Branche integration/trimeta-phase2, HEAD initial et distant 2d519cb005d3fdcf5f6dc5f042d4f0f1cfa528e5, arbre initial propre sur le serveur de développement. Branche locale de sauvegarde backup/d16-review-2d519cb. Historique remonté à 259a528 via c86b224, 720b5c9, b7f2ef3, dd7c3ab, 0fe0b23, c063c94, dedd445, a20c86f, 615dffe et 2d519cb. Les changements couvrent le tableau de bord, les traductions, le profil 1016, les permissions, le registre, la résolution et les événements. Aucune activation permanente ajoutée. Production et coffre hors intervention.

Le volume de qualification dédié était libre de tout conteneur actif. L’ancien conteneur de correctif tableau de bord était arrêté. Copie préalable en répertoire privé, test gzip réussi. Essais en conteneurs jetables sans réseau avec l’image scientifique locale et le code de la branche monté en lecture seule. Après essais, comparaison tar réussie pour Data.fs et le contenu archivé de blobstorage. SHA-256 de Data.fs avant et après : decbc966ec73415c366774ecd8e30463b600668ba3c2bfed13bcb92721ef323a. Répertoires privés de preuves sur le serveur : /home/srv/d16-audit-A6erIO (initial), /home/srv/d16-audit-1Dveu6 (final). Aucune donnée de qualification à versionner.

## Défauts du jalon

P0 : 0 établi. P1 : 3. P2 : 1. P3 : 0. Le décompte exclut Q16, déjà constaté sur la Phase 1, et les fonctionnalités explicitement différées.

| ID | Référence dans l’add-on | Preuve et impact | Correction locale et contrôle |
|---|---|---|---|
| D16-01 P1 | security/snapshot.py, collect_analysis et collect_analysis_graph ; coa/templates/results.pt:95 et 101 | Changer uniquement rangecomment dans getResultsRange conserve exactement l’empreinte V2 du graphe simulé, alors que le gabarit utilise cette donnée pour expliquer un résultat hors plage. Une approbation pouvait rester associée à une interprétation modifiée. | Couvrir la plage complète et identifier le nouveau format V3. Le test de mutation échouait avant et réussit après. Contrôle natif sur six dossiers, avec tests de publication distincts. |
| D16-02 P1 | security/resolver.py, _resolve_context et protect_read | Une autorisation lit l’analyse et peut alimenter une écriture sur un autre objet persistant. Les conflits sur deux écritures du seul registre ne couvrent pas cette relation. | Enregistrer auprès de ZODB les versions lues de l’échantillon, des analyses et des calculs. Test à deux connexions : modifier l’analyse puis tenter de commiter la décision sur l’échantillon produit ConflictError. Le test porte sur ce couple d’objets, pas sur toutes les dépendances de permissions. |
| D16-03 P1 | coa/email.py, TrimetaEmailView.publish_samples et publish ; SENAITE core bika/lims/browser/publish/emailview.py:82, 483–501 | Le chemin natif commite chaque échantillon et intercepte WorkflowException. Avec deux objets simulés et refus du deuxième, le test attendant la propagation échouait. La vue pouvait ensuite atteindre le traitement de courriel. Aucun message transmis. | Conserver les transitions natives et le regroupement, laisser remonter tout refus, effectuer un commit après le lot complet. Test avec compteur de commits : zéro sur refus, un sur succès. Une erreur SMTP après commit et la livraison exactement une fois restent hors garantie. |
| D16-04 P2 | security/native.py, read_native_facts ; security/scope.py, check_object_scope ; security/publication.py, publication_approval_valid | Un conflit de lecture intercepté par except Exception devient un refus ordinaire. Le test initial observe l’absence de ConflictError attendue. Le moteur de transaction perd la possibilité de réessayer normalement. | Relancer spécifiquement ConflictError dans les trois fonctions. Contrôle dans l’environnement ZODB natif ; autres erreurs toujours traitées en refus. |

## État des mécanismes et risques résiduels

- Contrôle d’accès : les droits techniques, d’approbation et de publication sont séparés par rolemap.xml avec acquire=False. v1016.upgrade réimporte le rolemap. La décision exige identité, capacité, droits natifs et périmètre. Les rôles externes et administratifs exclus sont vérifiés en contexte. Les rôles cumulés restent soumis à l’indépendance des acteurs. Les chemins HTTP, CSV, téléchargements individuels ou groupés, listings et API restent à recetter avec deux clients et des permissions révoquées.
- Provenance : contributors_from_ledger vérifie la continuité des numéros de révision, les raisons et les acteurs. current_technical_verifiers exige une couverture par analyse et des acteurs distincts. initialize et record_technical_verification sont des primitives serveur : la qualité des identités dépend aussi de leur futur appelant. Le registre est un attribut persistant modifiable par du code privilégié. SHA-256 ne signe aucun événement.
- ABA : deux modifications enregistrées augmentent la révision y compris en cas de retour à la valeur initiale. Un aller-retour absent du registre peut redonner la même empreinte. L’enregistrement automatique des événements et l’initialisation des dossiers historiques sont indispensables avant activation.
- Empreinte : valeurs brutes, unités, limites, réquisitions de vérification, interims, formules et dépendances sont couvertes. Les références de méthode et d’instrument sont identifiées par UID. Un changement interne à l’objet référencé, les données réception de l’échantillon et certains libellés du rapport ne sont pas entièrement liés à la décision. Les textes sont décodés strictement en UTF-8 ; aucune équivalence Unicode NFC/NFD imposée. Les types non supportés sont refusés. Le graphe est retraversé lors du contrôle de publication : coût à mesurer sur de gros dossiers.
- Compatibilité : V3 invalide par comparaison les empreintes V2 même pour un dossier inchangé. Ne pas réécrire ou réapprouver automatiquement un ancien dossier. Définir la reprise métier et tester une nouvelle révision vérifiée avant adoption. Les consultations historiques n’ont pas reçu de nouveau garde dans cette intervention.
- Transactions : readCurrent couvre les objets explicitement enregistrés sur la connexion. La récursivité des champs persistants, la configuration des habilitations, les objets portant les permissions locales et les références indirectes nécessitent des contre-essais concurrents supplémentaires. Les tests sur MappingStorage et les transitions sur un site isolé ne démontrent pas tous les scénarios de compétition sur FileStorage.
- Workflow : CMFCore notifie IActionWillBeInvokedEvent avant le try dans _invokeWithNotification. Un refus à cet endroit évite le chemin Python 2 incompatible avec with_traceback. Le second contrôle intervient avant transition. Le gestionnaire ne corrige pas les autres exceptions natives. Le test installe puis retire les abonnés, réalise une véritable transition autorisée et son rollback. Prépublication, retest et analyses de contrôle ne sont pas des filières qualifiées ; les états non reconnus sont refusés par le résolveur.
- Effets externes : Impress storage.py:116 comporte un commit. Le fournisseur de partage Impress actions/providers.py:187 appelle directement le service de messagerie. La surcharge de courriel du client ne couvre pas ces autres points. Il faut une décision métier sur le partage provisoire, un contrôle d’autorisation avant tout effet externe, et une recette avec collecteur SMTP factice, lots mixtes et reprises. Aucun test d’intrusion ni envoi réel.
- Les abonnés permanents, l’interface de décision finale, les partitions, contre-analyses et QC restent dans le périmètre futur défini par le cahier des charges. Une matrice HTTP bout en bout avec comptes externes, un refus après révocation, des PDF définitifs et la reprise après modification concurrente restent à qualifier avant production.

## Essais et limites

| Suite | Avant | Après | Nature |
|---|---:|---:|---|
| make test-pure | 589 | 590 | Logique isolée Python 3 |
| test-scientific-resolver-native.py | 34 | 34 | Comptes de test, états préparés, abonnés temporaires et transitions réelles ciblées |
| test-scientific-rolemap-native.py | 29 | 29 | Profil, migration et habilitations en environnement natif |
| test-scientific-publication-native.py | 12 | 12 | Contrat d’approbation sur données isolées, sans SMTP |
| test-scientific-scope-native.py | 6 dossiers / 42 analyses | 6 / 42 | Comparaison de périmètre natif |
| test-scientific-ledger-zodb.py | 9 | 11 | MappingStorage, conflits, rollback et propagation |
| test_coa_delivery | Test ajouté négatif reproduit avant correction | 10 | Vues natives, fixtures et doubles pour workflow et transaction |
| test-senaite-qualification.sh | Historique Phase 1 | 43 | API natives et pagination simulée ; ne remplace pas un export intégral |

Aucun total de tests distincts déduit par addition. La suite de pagination native avait déjà réussi malgré Q16 sur le rendu anglais complet de 259a528. Aucun changement du sous-arbre coa entre cette référence et le HEAD initial. La campagne D16 ne requalifie pas ce PDF final. La référence est donc une base Git de comparaison, pas un visa indépendant de mise en production.

## Décision de livraison

Publication des quatre correctifs sur la branche d'intégration demandée séparément apr?s revue. Le verdict de qualification compl?te demeure NON VALIDÉ. Condition de reprise : statuer sur la compatibilité des approbations V2 et sur le partage des brouillons, puis recetter les circuits autorisés en environnement isolé avec des PDF réels, et clôturer Q16. Aucun changement sur main, sur le serveur de production ou dans les bibliothèques SENAITE installées.

# C06 — Recherche des échantillons par code et provenance

## Diagnostic
Dans SENAITE 2.6.0, ListingView.search utilise listing_searchable_text
du catalogue senaite_catalog_sample. L'index FieldIndex getSampleCode
existe déjà (tri et filtre exact), mais son contenu n'est pas ajouté
automatiquement au texte du moteur général. Le même problème concerne
Origin. L'identifiant natif, le lot ClientSampleID, le client et le type
d'échantillon sont déjà fournis par l'indexeur natif.

## Solution
Enregistrer un adaptateur nommé IListingSearchableTextProvider pour
IAnalysisRequest et ISampleCatalog, via l'extension officielle de core
2.6.0 (docs/adapters/listing_searchable_text_index.rst). Il retourne
uniquement SampleCode et Origin, lus par get_field_value, avec variantes
sans accents et dédoublonnage. Pas de modification des valeurs, pas de
nouvelle permission, pas de requête non restreinte dans le code ajouté.
Le moteur natif conserve sa tokenisation, sa recherche par préfixes,
ses opérateurs, ses restrictions client/état, filtres, tris et pagination.
La liste d'échantillons et le tableau de bord partagent ce catalogue.
L'insensibilité à la casse dépend du normaliseur natif.

La migration 1013 -> 1014 reconstruit seulement listing_searchable_text
via l'API de catalogue native, pour les anciennes fiches. Installation
neuve : même reconstruction. Rejouable sans création de doublons.
Sauvegarder avant toute opération; prévoir la réindexation hors des
heures de saisie. Aucun échantillon, résultat, PDF ni historique modifié.
Aucun nouvel index créé.

Limites : le moteur actuel ne garantit pas une égalité stricte ni une
sous-chaîne arbitraire à l'intérieur d'un token. Les variantes sans
accents sont ajoutées aux deux champs concernés, pas à tous les champs
natifs. Recherche exacte explicite, sous-chaîne arbitraire, recherche
avancée multi-interface (rapports, équipements, stocks, etc.) relèvent
de D28. Les droits effectifs doivent être contrôlés sur l'instance.

## Recette du 02/12/2026
Après sauvegarde, récupérer fix/c06-sample-search; make test-pure,
puis make redeploy-addon COMPOSE="docker compose".
Exécuter les mises à jour de profil dans l'ordre 1012 -> 1013 (si
nécessaire) -> 1014. Ne pas reconstruire manuellement tout le catalogue.

Dans la liste des échantillons et trimeta-dashboard :
- TEST-REC-004 : VN-0002 (seul sur les données de recette).
- test-rec-004 : même résultat.
- TEST-REC : les cinq échantillons de recette.
- Andapa : VN-0002.
- Sambava : VN-0001 et VV-0001.
- LOT-TEST-004 et VN-0002 : recherche native inchangée.
- Terme absent : aucun résultat.
- TEST-REC combiné au lot LOT-TEST-004 : VN-0002.
- Combiner avec période, client, type, provenance, plage vanilline;
  vérifier résultats, pagination, tri, export CSV de la sélection.
- Sur un nouvel échantillon fictif, modifier le code et la provenance;
  l'ancien terme ne doit plus le retrouver, le nouveau doit le retrouver.
- Contrôler avec un contact client autorisé et un compte non autorisé;
  aucun échantillon hors périmètre ne doit devenir visible.
- Tester variantes accentuées/non accentuées sur des fiches fictives.
- Contrôler que le PDF, les données et les résultats historiques sont
  inchangés.

Les 7 tests unitaires de fournisseur ont été exécutés localement avec
doublures des fonctions compat et indexers; le code et le fichier de
tests correspondent aux blobs GitHub. Les 5 tests du catalogue réel
sont ajoutés mais non exécutés ici. La recette UI et les permissions
effectives restent à confirmer sur le serveur.

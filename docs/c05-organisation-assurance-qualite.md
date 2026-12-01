# C05 — Organisation des 41 champs d'assurance qualité

## Constat
Le séparateur JavaScript historique ne s'appliquait qu'à base_edit/edit.
La fiche principale utilise le viewlet natif sampleheader (SENAITE 2.6.0),
qui assemble plusieurs champs dans une ligne selon la configuration.
Ajouter des titres à ces lignes ne suffit pas à délimiter les groupes.

## Solution
Le viewlet spécialisé conserve SampleHeaderViewlet et son traitement
natif de soumission, validation, widgets et réindexation. Le gabarit
dérivé du template GPL-2.0 natif présente les champs AQ séparément,
dans le même formulaire. Les autres champs gardent leur ordre et
leur disposition. Les champs AQ visibles dans la configuration sont
regroupés selon SECTIONS, sans doublon; ceux qui ne sont pas lisibles
ou rendables pour l'utilisateur restent exclus. Une section sans champ
visible est omise. Toutes les sections disponibles restent déployées
pour faciliter les contrôles et éviter de masquer une erreur de saisie.
La configuration de visibilité est respectée, mais la disposition AQ
est désormais indépendante du placement prominent/standard : c'est
un choix de présentation, sans écriture dans le registre.

Sept sections : extraction (3), HPLC (4), humidité (3), activité de
l'eau (3), équipements (16), consommables (7), validation/transmission
(5). Libellés FR/EN et style vert-gris Trimeta. Le formulaire historique
d'édition conserve ses séparateurs améliorés, sans duplication dans
la fiche principale. Les champs, types, identifiants, valeurs,
vocabulaire, règles facultatives et suggestions restent inchangés.
Aucune migration de données ou de profil propre à C05.

La couche Trimeta spécialise désormais explicitement ISenaiteCore et
IBikaLIMS pour résoudre les vues spécialisées sans dépendre de l'ordre
de déclaration de couches soeurs. Le nom de la couche et les
permissions déclarées ne changent pas. Vérifier l'ensemble des vues
personnalisées pendant la recette cumulative.

## Vérifications
Le fichier presentation.py a été reproduit octet pour octet (blob
17081f711e660e4d0f212d5ce4500bdd4dcfeea0) et testé localement avec
900 configurations synthétiques de visibilité, ordre, chevauchement
et nombre de colonnes. Aucun échec. Six tests unitaires ajoutés au
harnais, un test de résolution du viewlet dans le site réel ajouté;
ces suites complètes et le rendu TAL réel restent à exécuter.

## Recette du 02/12/2026
- Sauvegarde, récupérer fix/c05-quality-sections, make test-pure puis
  make redeploy-addon COMPOSE="docker compose". Vérifier le profil
  1014 (étapes 1013 et 1014 si non encore appliquées).
- Ouvrir VR-0001 : vérifier 7 titres et 41 champs si tous visibles.
  Contrôler les dates, opérateurs, valeurs OK/NOK et lots existants.
- Vérifier VN-0001 et un nouvel échantillon de recette vide. Les champs
  doivent rester facultatifs et invisibles à la création.
- Tester la sauvegarde native, rechargement, suggestions des quatre
  solvants et numéros de série, édition historique base_edit, et les
  erreurs de validation sur une fiche fictive.
- Contrôler les droits de lecture/modification, un champ masqué dans
  manage-sample-fields, l'absence de titres vides ou de doublons,
  les petites largeurs d'écran, puis rétablir la configuration de test.
- Vérifier les autres vues Trimeta (C11, COA, recherche, dates) et
  les PDF archivés. Pas de publication ni d'envoi de mail en recette.

Ne pas fusionner avant validation de l'instance réelle.

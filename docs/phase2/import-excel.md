# Saisie en masse sous SENAITE 2.6

## Avant le premier import

Le personnel habilité crée ou vérifie les référentiels dans le LIMS. Pour les échantillons, enregistrer les clients et leurs contacts, les types d’échantillons, les analyses et les réceptionnistes. Pour le stock, vérifier les catégories, unités, états et emplacements. Un texte libre ou une quantité se saisit directement. Les mouvements autorisés dépendent de l’article et du rôle de l’utilisateur.

Les listes reflètent les valeurs accessibles à la date du téléchargement. Après ajout d’une valeur ou modification des droits, télécharger un nouveau gabarit. L’ajout d’une propriété au schéma SENAITE nécessite une prise en charge explicite par le module d’import.

## Procédure

1. Ouvrir le tableau concerné. Utiliser les boutons en bas à droite. Pour modifier des objets existants, les sélectionner lorsque le tableau propose cette action.
2. Dans **Exportation**, choisir **Gabarit à remplir** pour la saisie ou **Tableau Excel** pour une copie des lignes affichées. Seul le gabarit est réimportable.
3. Remplir les cellules bleues obligatoires de chaque ligne utilisée. Les cellules jaunes sont facultatives, les grises sont protégées. Conserver le format Texte, les en-têtes et les feuilles du classeur. Ne pas utiliser de formules. Respecter les formats de date indiqués.
4. Sélectionner les valeurs proposées. Pour les créations d’échantillons, choisir les libellés complets, y compris la précision entre parenthèses en cas d’homonymie. Conserver les identifiants entre crochets dans les autres gabarits qui les affichent. Pour plusieurs analyses ou libellés de lot, séparer les références complètes par un point-virgule. Vérifier que le contact appartient au client.
5. Enregistrer au format XLSX. Revenir sur le même écran, avec le même compte, puis choisir **Importation**. Corriger les erreurs signalées avant de représenter le fichier. Après une création réussie, télécharger un gabarit neuf pour le lot suivant.

## Périmètre

Les gabarits de création couvrent jusqu’à 50 lignes par fichier. Ils concernent les séries, clients, contacts, réceptions simples, consommables, équipements, emplacements, audits et actions correctives. Des formulaires dédiés traitent les répétitions, mouvements de stock, modifications des échantillons et résultats d’analyse. Les choix proposés dépendent des droits et des données de chaque ligne.

Les référentiels pris en charge pour la création sont les types d’échantillons, points de prélèvement, catégories d’analyse, libellés de lots, états d’échantillon, types et emplacements d’instruments, écarts de prélèvement, matrices, types de pièces jointes et de contenants, fabricants, sous-groupes et lieux de stockage.

Créer les matrices et les types de contenants avant les types d’échantillons. Renseigner la durée de conservation en minutes entières, le volume avec son unité, un préfixe unique et le caractère dangereux (Oui ou Non). Les points de prélèvement peuvent ensuite référencer plusieurs types séparés par un point-virgule. Les catégories d’analyse nécessitent un département existant. Les réglages avancés des étiquettes et les coordonnées GPS restent accessibles dans la fiche.

Pour les conditions d’analyse complémentaires, les champs personnalisés non pris en charge et les opérations de validation, conserver le parcours manuel. Les contrôles du serveur restent applicables même si le logiciel de tableur autorise le collage d’une valeur hors liste.

## Modifier les fiches existantes

Les gabarits des clients, contacts, séries ouvertes, référentiels pris en charge, stocks, emplacements, audits et actions correctives reprennent les fiches accessibles. Choisir **Fiches existantes** ou **Gabarit vierge**. Au-delà de 50 fiches, sélectionner la plage souhaitée. Les fiches suivent l’ordre interne de la rubrique, indépendamment des filtres du tableau web. Vérifier les références avant diffusion du fichier.

Pour les clients, le gabarit propose le nom, l’identifiant, l’adresse mail, le téléphone, le fax et le numéro fiscal. Modifier les cellules déverrouillées sur la ligne existante. Effacer la valeur d’un champ facultatif le vide. Les lignes libres servent aux créations. Ne pas déplacer les lignes, modifier leur référence ou trier une colonne isolément. Un changement des valeurs exportées, des droits ou de l’ordre des fiches peut invalider la page. Dans ce cas, réexporter et reporter les modifications.

Un changement de quantité passe par un mouvement. Les échantillons existants se modifient depuis la sélection d’un même client, les résultats depuis la feuille d’analyse. Leurs habilitations et leurs étapes de validation restent applicables.

## Journal des opérations

L’administrateur accède au journal à partir du lien **Journal des opérations** ou de l’adresse relative `@@trimeta-excel-log` à la racine du site. Les dates et les filtres sont en UTC. La recherche porte sur les références, les auteurs, les rubriques, les motifs et les valeurs enregistrées. **Voir les valeurs** affiche les différences. Une opération Excel peut également déclencher un événement natif ou une transition.

Les événements de contenu concernent les opérations web d’écriture signalées par SENAITE. Pour les fiches existantes, la première observation peut ne contenir que la nouvelle valeur. Les champs capturés sont limités pour ne pas enregistrer les mots de passe, les fichiers ni les formulaires bruts. Le journal ne reconstitue pas les opérations antérieures à l’installation. Les historiques métier, notamment le journal des mouvements, restent disponibles. Le journal est conservé dans la même base ZODB et doit être inclus dans les sauvegardes.

## Archivage

Seul un administrateur dispose de la colonne **Motif d’archivage** pour une ligne existante. Compléter uniquement cette colonne pour archiver. Ne jamais supprimer une ligne Excel pour demander un archivage. Les clients, contacts et référentiels sont désactivés via le workflow. Pour les séries, l’action est la clôture. Les stocks doivent être à zéro, sans matériel en service ni instrument lié. Un emplacement ne doit plus avoir d’article affecté. Un audit doit être clôturé, une action corrective vérifiée. Les données scientifiques conservent leur cycle de vie propre.

**Archiver la trace** exige un motif et masque l’entrée de la vue courante. **Inclure les archives** permet de retrouver l’original. Le retrait lui-même reste visible. Cette opération ne supprime aucune fiche.

## Création d’échantillons

Sur le formulaire d’ajout, **Exportation** et **Importation** se trouvent à droite des commandes d’enregistrement.

- **Nouveaux échantillons** fournit un gabarit vierge. Remplir une ligne par échantillon, en renseignant les cellules bleues et en utilisant les listes du laboratoire.
- **Fiches existantes** permet de choisir un client puis, si nécessaire, un groupe de 50 fiches modifiables. Conserver les identifiants, les lignes et leur ordre. Seules les modifications autorisées sont enregistrées et journalisées.
- **Tableau Excel** fournit une copie des champs visibles de la saisie en cours pour consultation. Utiliser les gabarits pour la réimportation.

Enregistrer les saisies manuelles avant une importation. Conserver le format .xlsx (Excel 2007 dans LibreOffice). Importer le gabarit dans le même contexte avec le compte qui l’a téléchargé. En cas de conflit, télécharger un nouvel exemplaire.

Si un référentiel obligatoire ne propose aucun choix accessible, le téléchargement de création est arrêté. Vérifier les clients et leurs contacts, les types, les services d’analyse et les contacts du laboratoire actifs. Un contact doit appartenir au client de sa ligne. La présence d’un contact pour un autre client ne suffit pas. Les cellules obligatoires vides sont regroupées par colonne et par lignes avant création. Les contrôles de cohérence et de droits restent applicables après correction.

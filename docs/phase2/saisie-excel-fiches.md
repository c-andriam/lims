# Saisie Excel des fiches échantillons

## Utilisation en recette

1. Enregistrer d'abord les changements à l'écran. Dans « Saisie Excel par lot »,
   saisir les autres identifiants SENAITE du même client, séparés par des espaces
   ou des retours à la ligne. La fiche ouverte est incluse automatiquement.
   Limite retenue pour la recette, 50 fiches par fichier.
2. Exporter. Conserver le fichier sur un poste habilité. Il peut contenir
   des contacts et des données internes. La protection des cellules ne chiffre
   pas le fichier.
3. Modifier uniquement les cases jaunes de l'onglet Trimeta. Conserver les
   deux lignes d'en-têtes, l'ordre, le format **Texte**, les identifiants et
   toutes les lignes. Les cellules grises sont protégées. Pour une saisie
   partielle, laisser les autres cases intactes. **Une case jaune vide
   conserve la valeur en base**. Pour effacer, utiliser la fiche SENAITE.
4. Enregistrer en .xlsx et importer depuis la même fiche avec le même compte.
   Vérifier le nombre de fiches mises à jour et les éventuelles alertes NOK.
   Les fiches restent modifiables selon le workflow. Pour une autre saisie,
   exporter à nouveau. Si le modèle est périmé, comparer avec l'export frais
   avant de reporter les modifications.

## Valeurs acceptées

- Les colonnes suivent les sections visibles de la fiche, du client à la
  transmission. La première ligne porte les noms techniques. La seconde
  porte les libellés avec les codes de choix disponibles pour les listes
  standard. Les identifiants, lots et codes conservent leurs zéros initiaux.
- Pour les nombres décimaux, utiliser 13,56 ou 13.56, sans groupement de
  milliers. La précision du champ s'impose. Aucun arrondi d'import.
  Cases à cocher, 1 pour oui et 0 pour non.
- Pour les dates, utiliser 2026-12-15 ou 2026-12-15 14:30 pour un champ
  avec heure. Les secondes sont facultatives pour les heures. Les valeurs
  numériques de dates Excel sont refusées.
- Pour les références, recopier la valeur complète « Nom [UID] » d'une
  autre ligne autorisée ou utiliser l'UID SENAITE de 32 caractères
  hexadécimaux. Séparer les références multiples par un point-virgule.
  Un nom seul ne permet pas d'identifier une personne de façon univoque.
  Contrôles du type, de l'activité, de la visibilité et du rattachement client.
- La facture, le signataire final, le client, le modèle, le type et la date
  de publication restent protégés même si un compte technique possède
  davantage de droits. Les droits du formulaire peuvent verrouiller d'autres
  cases. Les champs non visibles sur une fiche restent vides et protégés si
  une autre fiche du lot les affiche. Les types inconnus restent protégés.
- Le flux ne crée aucune fiche. Il ne soumet aucun résultat, ne signe aucun
  COA et ne déclenche aucune diffusion. Les résultats analytiques de la
  feuille de travail suivent le circuit CSV distinct. Les NOK alertent
  sans modifier la règle d'approbation.

## Contrôles et limites

Les deux opérations exigent POST, un jeton CSRF valide et les droits internes
de lecture et de modification sur chaque fiche. Les rôles client, invité
client et inspecteur sont exclus même en combinaison. Les états acceptés
sont limités par la liste de sample_excel.allowed et les permissions natives.
L'empreinte authentifiée par Plone lie l'utilisateur, la sélection ordonnée,
les valeurs initiales, les droits de saisie, les versions ZODB et les états.
La vérification recalcule le modèle à partir des objets actuels. Le changement
d'une valeur protégée, même en supprimant la protection Excel, refuse le lot.

Le lecteur traite uniquement les valeurs texte du sous-ensemble XLSX prévu.
Limites de 2 Mio compressés, 16 Mio décompressés et 200 colonnes. Il écarte
les formules, les pièces non prévues, macros, liens externes et entités XML.
Ne pas ajouter de feuille, de mise en forme riche, de commentaire ou de lien.
Le serveur compare les valeurs et ignore la couleur des cases. Un collage
dans la mauvaise colonne **modifiable** peut rester valide. Contrôler les
identifiants avant import. La protection ne détecte pas une erreur métier
qui respecte le type et les règles du champ.

Le code échantillon modifié est contrôlé sur le lot et l'index getSampleCode.
L'absence d'index bloque ce changement. Cette vérification ne démontre pas
l'unicité globale lors de deux créations concurrentes sur des objets distincts.
La validation précède les écritures par IDataManager. Une exception annule
le lot. Le commit appartient à la transaction Zope. Un conflit de version
impose de recharger. En cas de perte de connexion, réexporter avant de
décider de rejouer. Aucun mécanisme de reprise à mi-fichier.

## Vérifications avant production

Rejouer dans Excel réellement utilisé sur les postes FR et EN, notamment
les conversions automatiques, listes, dates avec fuseau horaire, copier-coller,
adresses et contacts. Vérifier par rôle les champs visibles et protégés
avec la configuration finale, les restrictions des sélecteurs de références,
les échantillons partitionnés et les changements d'état. Tester 50 lignes,
les requêtes concurrentes, la perte réseau et l'historique après commit.
La recette synthétique annule ses transactions et ne démontre pas ces points.

## Depuis la liste des échantillons

Cocher de 1 à 50 fiches visibles du même client. Ouvrir « Importer » et
exporter le modèle Excel de la sélection. Pour importer, recocher exactement
ces fiches sur la page visible. Le tri de la liste peut changer. L'ordre des
lignes dans le fichier doit rester intact. Le serveur trie les UID du lot,
réévalue les accès et vérifie la correspondance intégrale avec le modèle.
Une fiche manquante, étrangère ou en double bloque la demande. Les éléments
hors page ne sont pas inclus. Après import, la première fiche dans l'ordre
des UID s'ouvre. La fiche individuelle garde son accès par identifiants.
Le tableau de bord de consultation et les exports PDF n'offrent pas d'import.

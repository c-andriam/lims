# Stock et inventaire du laboratoire

## Accès et responsabilité

L'extension Trimeta fournit une page du site SENAITE 2.6.0, accessible
depuis « Stock et inventaire » dans la barre latérale et directement par
`/senaite/@@trimeta-inventory` si le site se nomme senaite. Le thème,
le gabarit de page, les messages et les formulaires sont ceux du LIMS.
Ce registre complète le suivi natif des instruments et de leur maintenance.

| Profil au niveau du site | Droits |
| --- | --- |
| Analyst | Consultation, consommation, mise à disposition et retour |
| LabManager et Manager | Droits précédents, création, modification, entrée, inventaire physique, rebut et emplacements |
| StockManager | Mêmes droits de gestion si ce rôle existe et a été attribué dans le site |
| Autres rôles seuls | Refus |
| Client, ClientGuest, RegulatoryInspector ou Anonymous, même en combinaison | Refus |

Aucun rôle ou compte n'est créé par cette fonctionnalité. La gestion
s'appuie sur les rôles au niveau du site. La gestion des fiches et de leurs listes est réservée aux responsables.

## Démarrage et utilisation

1. Dans **Emplacements**, vérifier les placards 1 à 12, la paillasse et
   la salle de stock. Pour ajouter un placard, saisir son nom puis son
   occupation. Un nom existant actualise sa fiche. Le retrait est bloqué
   tant qu'une fiche y est affectée, même si son solde est nul. Déplacer
   les fiches au préalable. Le journal conserve les anciennes affectations.
2. Choisir **+ Consommable** ou **+ Matériel**. Utiliser un code unique
   stable par lot ou matériel et par emplacement. Les lettres du code
   sont converties en majuscules. Exemples fictifs avec ETH-LOT01 et BAL-003.
   Une fiche porte une unité et un emplacement. Un changement d'emplacement
   déplace la fiche entière. Prévoir des codes distincts pour les lots ou
   emplacements différents. Ne pas réutiliser une fiche pour un nouveau lot.
3. Renseigner le type, la désignation, l'état, la criticité, l'unité,
   l'emplacement et la quantité disponible initiale. Conditionnement,
   série ou lot, fournisseur, péremption, observation et seuil d'alerte
   sont facultatifs. La criticité obligatoire apparaît en rouge, la
   facultative en jaune. Les libellés restent lisibles sans les couleurs.
4. Utiliser **Mouvement** pour chaque opération réelle. Le stock ne change
   jamais à partir d'une analyse. Les observations sont facultatives pour
   les fiches, les mouvements, les inventaires et les emplacements.
   Indiquer si possible le bénéficiaire, le motif et la référence du bon.
5. Pour corriger un écart, utiliser **Inventaire physique** et saisir le
   nombre disponible constaté, sans compter le matériel déjà sorti.
   Le journal conserve l'ancien solde et le nouveau. Aucun effacement de
   mouvement ni modification directe du stock initial ou final.

## Règles de calcul

Le disponible est le stock initial augmenté des entrées et des écarts
d'inventaire, diminué des consommations, des mises à disposition encore
en cours et des rebuts. Le matériel ne peut pas être consommé. Un retour
ne peut pas dépasser le nombre sorti. Une consommation, une mise à disposition
ou un rebut ne peuvent pas rendre le disponible négatif. Le statut « Non
utilisable » et une date de péremption dépassée empêchent l'usage ou la
mise à disposition. L'alerte se déclenche dès que le disponible atteint
le seuil, zéro par défaut. Les dates du registre sont en UTC.

Les litres sont arrondis **au demi-litre le plus proche pour chaque saisie**,
avant de calculer le solde. À égale distance, le demi-litre supérieur est
retenu. La valeur brute et la valeur retenue figurent dans le journal des
mouvements. Les points et les virgules sont acceptés. Aucun regroupement
des milliers. Un nombre positif ramené à zéro est refusé pour éviter de
perdre une saisie. Pour un suivi plus fin, créer dès le départ une fiche
en mL. Il n'y a pas de conversion automatique entre unités.

| Saisie (L) | Retenu (L) |
| --- | --- |
| 1,2 | 1 |
| 1,25 | 1,5 |
| 1,5 | 1,5 |
| 1,75 | 2 |
| 1,8 | 2 |

Pièces, paquets et boîtes exigent des nombres entiers. Les autres unités
acceptent jusqu'à six décimales. Le seuil utilise le pas de l'unité.
Les types de consommables proposent Liquide et Solide. Ceux du matériel
démarrent vides. Pour ajouter un autre choix, saisir son libellé directement.
Les suggestions de types, conditionnements, unités, états et occupations
sont mémorisées après validation, sans distinction de casse, d'accents ou
d'espaces redondants. Les catégories, opérations et criticités qui pilotent
les calculs ou les autorisations restent contrôlées.

Les emplacements vides passent à « Partiellement rempli » au premier stock
et repassent à « Vide » lorsque le dernier article quitte le lieu. Plein
et Indisponible sont déclaratifs. Un nouvel article ou une entrée y est
refusé. Il n'existe pas de capacité volumétrique calculée. Seuls les
libellés prédéfinis déclenchent les règles spécifiques.

## Excel et traçabilité

Depuis la liste, filtrer entre 1 et 50 fiches et exporter le modèle des
mouvements. Remplir uniquement les trois colonnes jaunes, au format Texte.
Les codes sont use (consommation), issue (sortie matériel), return (retour),
receive (entrée), count (quantité disponible constatée) et retire (rebut).
Une ligne par fiche et par export. Une ligne entièrement vide dans ces
trois colonnes conserve le stock. Après toute écriture, réexporter.
Ce classeur ne crée aucune fiche et ne remplace pas le journal.

Les mouvements sont enregistrés dans une annotation du site, dans la ZODB
du LIMS. Le serveur vérifie le compte, le rôle, POST, le jeton CSRF et
la preuve du modèle ou du formulaire liée à la révision du registre.
Toute opération sur le stock rend les exports et formulaires précédents
obsolètes, même pour un autre article. Le lot est atomique. Après une perte
réseau, consulter le journal avant de réessayer.

Le journal numéroté conserve auteur, heure UTC, action, code, état avant
et après, valeurs saisies et observations. Il n'offre aucune suppression
dans l'interface. Ce journal applicatif ne constitue pas une preuve
cryptographique indépendante de la base. Le rapprochement des prêts est
quantitatif par fiche. L'observation n'impose pas de bénéficiaire nominatif.

## Qualification

Le 15 décembre 2026, 645 tests unitaires dont dix pour le modèle de stock.
Le script d16-inventory.py en recette isolée a contrôlé le rendu des pages,
la lecture sans création du registre, la consommation et l'arrondi,
les sorties et retours, l'inventaire, le retrait des emplacements,
les droits Analyst et les exclusions, les imports partiellement invalides
et le rejet des modèles rejoués. Une instance ZODB en mémoire, distincte
du site, a confirmé la relecture du journal et le conflit entre deux
écritures sur le même stock. La transaction de recette est annulée.

Restent à qualifier sur navigateur le menu, les couleurs, les suggestions
et les formulaires, puis sur Excel réel l'aller-retour de fichiers. Vérifier
les comptes habilités, les grandes listes, la concurrence HTTP, la reprise
après interruption et la restauration du registre depuis une sauvegarde
de recette. Aucun déploiement ni migration de stock réel.

Le menu reprend la structure native de SENAITE 2.6.0 avec une icône de
trois colis de 16 px. Il suit le tableau de bord lorsque celui-ci est dans
la liste principale. L'entrée est marquée active sur la page d'inventaire.
Le script test_inventory_navigation.js vérifie ces points sur un DOM simulé
et contrôle l'absence de doublon. La recette SENAITE vérifie également le
lien fourni aux responsables et analystes et son absence pour les profils
exclus. L'accès direct est contrôlé indépendamment de la visibilité du menu.

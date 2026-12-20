# Saisie en masse sous SENAITE 2.6

## Avant le premier import

Le personnel habilité crée ou vérifie les référentiels dans le LIMS. Pour les échantillons, enregistrer les clients et leurs contacts, les types d’échantillons, les analyses et les réceptionnistes. Pour le stock, vérifier les catégories, unités, états et emplacements. Un texte libre ou une quantité se saisit directement. Les mouvements autorisés dépendent de l’article et du rôle de l’utilisateur.

Les listes reflètent les valeurs accessibles à la date du téléchargement. Après ajout d’une valeur ou modification des droits, télécharger un nouveau gabarit. L’ajout d’une propriété au schéma SENAITE nécessite une prise en charge explicite par le module d’import.

## Procédure

1. Ouvrir le tableau concerné. Utiliser les boutons en bas à droite. Pour modifier des objets existants, les sélectionner lorsque le tableau propose cette action.
2. Dans **Exportation**, choisir **Gabarit à remplir** pour la saisie ou **Tableau Excel** pour une copie des lignes affichées. Seul le gabarit est réimportable.
3. Remplir les cellules bleues obligatoires de chaque ligne utilisée. Les cellules jaunes sont facultatives, les grises sont protégées. Conserver le format Texte, les en-têtes et les feuilles du classeur. Ne pas utiliser de formules. Respecter les formats de date indiqués.
4. Sélectionner les valeurs proposées. Conserver les identifiants entre crochets. Pour plusieurs analyses ou libellés de lot, séparer les références complètes par un point-virgule. Vérifier que le contact appartient au client.
5. Enregistrer au format XLSX. Revenir sur le même écran, avec le même compte, puis choisir **Importation**. Corriger les erreurs signalées avant de représenter le fichier. Après une création réussie, télécharger un gabarit neuf pour le lot suivant.

## Périmètre

Les gabarits de création couvrent jusqu’à 50 lignes par fichier. Ils concernent les séries, clients, contacts, réceptions simples, consommables, équipements, emplacements, audits et actions correctives. Des formulaires dédiés traitent les répétitions, mouvements de stock, modifications des échantillons et résultats d’analyse. Les choix proposés dépendent des droits et des données de chaque ligne.

Les référentiels pris en charge pour la création sont les types d’échantillons, points de prélèvement, catégories d’analyse, libellés de lots, états d’échantillon, types et emplacements d’instruments, écarts de prélèvement, matrices, types de pièces jointes et de contenants, fabricants, sous-groupes et lieux de stockage.

Créer les matrices et les types de contenants avant les types d’échantillons. Renseigner la durée de conservation en minutes entières, le volume avec son unité, un préfixe unique et le caractère dangereux (Oui ou Non). Les points de prélèvement peuvent ensuite référencer plusieurs types séparés par un point-virgule. Les catégories d’analyse nécessitent un département existant. Les réglages avancés des étiquettes et les coordonnées GPS restent accessibles dans la fiche.

Pour les conditions d’analyse complémentaires, les champs personnalisés non pris en charge et les opérations de validation, conserver le parcours manuel. Les contrôles du serveur restent applicables même si le logiciel de tableur autorise le collage d’une valeur hors liste.

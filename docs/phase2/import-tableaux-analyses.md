# Import des tableaux d’analyses

## Mode opératoire

1. Enregistrer les saisies en cours et attendre la fin des sauvegardes.
   Sur la fiche, choisir Laboratoire ou Terrain. Sur la feuille de travail,
   choisir la vue classique ou transposée. Le bouton « Importer » ouvre les
   commandes du tableau. Elles sont aussi accessibles par le volet au-dessus
   du contenu.
2. Exporter le modèle correspondant. Le CSV de consultation standard ne
   contient aucune preuve d’origine et ne doit pas servir de modèle.
   Pour les seuls résultats numériques directs à son nom, utiliser le CSV
   UTF-8 à séparateur point-virgule. Pour les colonnes d’analyse, utiliser le
   classeur Excel. La vue transposée utilise le même modèle par analyse que
   la vue classique de la même feuille.
3. Le lot porte sur le périmètre admissible du tableau complet, indépendamment
   de la pagination et des filtres visuels. Contrôler les identifiants des
   fiches, les mots-clés et les unités avant saisie. Le classeur accepte
   50 analyses au maximum. Au-delà, passer par les fiches individuelles.
4. Conserver toutes les lignes et toutes les colonnes. En Excel, conserver
   aussi leur ordre et le format Texte. Modifier uniquement les cellules
   jaunes. En CSV, renseigner seulement Resultat. Une case de saisie laissée
   vide conserve la valeur. Pour effacer, utiliser la saisie manuelle.
5. Importer avec le même compte, dans le même tableau et dans la section
   du bon format. Contrôler la confirmation, les valeurs et les résultats
   recalculés. Aucune soumission, approbation ni publication ne découle
   de l’import. Réexporter après modification ou interruption réseau.

## Colonnes du classeur

| Colonne | Saisie selon droits et état |
| --- | --- |
| UID, Echantillon, Analyse | Toujours protégés |
| Result | Valeur numérique FR/EN sans groupement, texte simple ou code d’un choix unique autorisé. Une moyenne calculée reste verrouillée. |
| Mesure.R1, Mesure.R2 et autres mesures | Valeurs des mesures existantes visibles des calculs pris en charge. La création de répétitions passe par la fiche. |
| Unit | Unité autorisée sur l’analyse. |
| Method, Instrument | UID SENAITE de la référence compatible. Un résultat existant ou un verrou scientifique interdit le changement. |
| Uncertainty | Nombre positif ou nul si la saisie manuelle est autorisée. |
| Remarks | Texte simple, sans balises. |
| Hidden | 1 ou 0 si la colonne et sa permission sont disponibles. |
| ContactUID | UID d’un contact de laboratoire éligible au rôle Analyste. Le compte chargé du workflow reste inchangé. |

Le classeur de la fiche échantillon reste distinct. Voir
[la saisie des fiches](saisie-excel-fiches.md). Aucune commande d’import
n’est ajoutée au tableau de bord de consultation, aux contrôles qualité en
lecture seule, aux rapports publiés ou au journal d’audit.

## Sécurité et limites

Le traitement exige POST et un jeton CSRF. Le serveur vérifie l’utilisateur,
le point de capture, le contexte, les droits des champs, les états et les
révisions scientifiques. Les contrôles de l’interface Excel peuvent être
retirés par un tableur. Les contrôles côté serveur restent obligatoires.
Une ligne interdite ou une erreur après une première écriture annule le lot.
La relecture des valeurs demandées précède la fin de la requête.
Une donnée erronée mais admissible dans une cellule jaune nécessite toujours
le contrôle de l’opérateur.

Les opérandes de détection, dates de capture manuelles, résultats multivalués,
calculs non pris en charge et objets hors périmètre scientifique ne sont pas
ouverts à l’import. Vérifier en recette les rôles, les sélecteurs d’instruments,
les types de résultats et les configurations réellement utilisés. Les essais
techniques avec des classeurs générés en mémoire ne qualifient ni Microsoft
Excel sur les postes, ni le rendu des boutons dans le navigateur.

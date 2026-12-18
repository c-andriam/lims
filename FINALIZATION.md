# Registre de finalisation — Phase 2

Point de départ : bc5c783 (18 décembre 2026). Ce registre complète les
matrices existantes ; il ne remplace pas le cahier des charges original
ni la réception métier. Les statuts ci-dessous sont des états de suivi,
pas des résultats de tests nouveaux.

## Références

- [Matrice des besoins du laboratoire](docs/phase2/matrice-besoins-labo.md)
- [Matrice de réception actualisée](docs/phase2/reception-matrice-actualisee.md)
- [Extensibilité et périmètre](docs/phase2/principes-extensibilite-et-perimetre.md)
- [Association des lots et réactifs](docs/phase2/association-lots-reactifs.md)
- [Dates du stock et référentiel](docs/phase2/stock-acquisition-referentiel-reactifs.md)
- [Compléments COA](docs/phase2/coa-complement-informations.md)

## Finitions différables et critères de clôture

| ID | Sujet | Critère de clôture |
|---|---|---|
| FIN-001 | Pied de page COA | Pied de page commun, contacts dynamiques, statut et pagination sur chaque page des variantes FR/EN ; comparaison au spécimen. |
| FIN-002 | Téléphone et fax du laboratoire | Vérifier les accesseurs natifs BusinessPhone/BusinessFax et leur compatibilité avant correction ; tester valeurs absentes et renseignées. |
| FIN-003 | URL HTTPS | Vérifier le domaine de recette et la cible native des QR, sans contourner les droits d'accès. |
| FIN-004 | COA FR/EN | Requalifier les six PDF synthétiques, les codes graphiques, la pagination et les métadonnées ; préserver les PDF archivés. |
| FIN-005 | Inventaire | Recetter les variantes restantes, les anciennes fiches, les mouvements, imports/exports et la restauration ; conserver les preuves déjà obtenues. |
| FIN-006 | Matériels et métrologie | Recetter N11–N16 selon leur couverture réelle ; réutiliser Manufacturer/Model/Methods et les fiches natives ; confirmer le vocabulaire N13 et les rappels. |
| FIN-007 | Associations de lots | Recette 66 documentée réussie ; restent la concurrence spécifique, partitions/retests et le lien éventuel avec les empreintes scientifiques. |
| FIN-008 | Non-régression | Exécuter les suites applicatives et navigateur pertinentes ; enregistrer commit, identifiant de recette et résultat réel. |
| FIN-009 | Réception | Rapprocher les six interfaces avec le classeur original, les droits effectifs et les décisions métier ; aucune conformité globale présumée. |

Tous ces points restent ouverts jusqu'à preuve de clôture. Les contrôles
de sécurité, d'intégrité scientifique et de non-perte des données ne sont
jamais différables lorsqu'une modification les affecte.

## Implémentations et arbitrages à traiter avant clôture

- J32–J36 : vérifier la présence des cinq ratios natifs, obtenir les
  formules, unités, règles d'arrondi et de traitement des valeurs absentes,
  limites de détection et dénominateurs nuls approuvées. Ne pas inventer
  de formule.
- N11–N13 : identifier les écarts réels entre stock et instruments natifs
  avant ajout ; préserver les références historiques et éviter les doublons.
- N14–N16 : la matrice actualisée atteste déjà la fiche de vie, la
  métrologie et les rappels consultatifs sur données synthétiques.
  Identifier les écarts résiduels plutôt que réimplémenter le socle.
- D26–D29 : l'association dynamique, le formulaire individuel, la
  restauration et les refus après décision sont documentés comme réussis
  dans la recette 66 ; ne pas les considérer absents.
- Q4–Q11 : le registre audit, les actions/GANTT et les échéances ont une
  couverture synthétique documentée ; vérifier les écarts de réception.
- Les autres cellules I/V/N de la matrice doivent être confrontées aux
  sources actuelles et au paramétrage de recette avant modification.

## Règles de reprise

Travailler exclusivement sur recovery/phase2-wip. Vérifier HEAD et les
différences depuis la dernière reprise. Utiliser TODO(FIN-XXX) uniquement
dans le code concerné lorsque la finition est différée. Tester les
modifications avant commit/push, consigner les résultats réels et ne pas
affaiblir les tests existants. Aucun changement main ou production, aucune
activation SMTP réelle, aucun déploiement. En cas de formule métier
inconnue ou de recette inaccessible, consigner le blocage plutôt que
présenter une hypothèse comme validée.

## Relecture du classeur du 18 décembre et compléments depuis 39bbc600

Feuil1 relue sur les six interfaces. Cette mise à jour complète la matrice
du 17 décembre. Les champs facultatifs ne déclenchent aucune migration.

- A3–A16 et G3–G6. Vérifier la visibilité réelle des clients et contacts,
  le code attribué par le client et les services accessibles à chaque profil.
  Aucun élargissement implicite des droits.
- D7, D26–D32 et D41–D42. Les champs de fin d’extraction, les dates des
  solvants et la filtration/dilution existent déjà dans qualitydata/extender.py.
- D22–D25. Date et conformité C4/C5 et allure générale HPLC distinctes
  du standard et du blanc. Les deux nouveaux contrôles visibles alimentent
  l’alerte NOK. Vérifier avec le laboratoire si le standard doit être masqué.
- D33–D54. Les résultats restent ceux des analyses natives. Contrôler
  les services, les unités, les méthodes et les répétitions, dont l’extrait sec.
- D55–D61. Contact du laboratoire, version déclarée de 1 à 5, type et détail
  de la remarque complètent la date, le mode et les actions NOK. Ces valeurs
  décrivent la transmission. Elles ne prouvent ni la livraison ni une
  séquence automatique. Définir la règle de renumérotation à la réémission
  avant de la lier aux révisions scientifiques. Les PDF archivés sont conservés.
- J3–J41. PO présent dans coa_body.pt. Garder ouverte la validation FR/EN,
  des habilitations et du catalogue. Voir docs/phase2/ratios-analytiques.md
  pour les prérequis scientifiques de J32–J36.
- N11–N13. La fiche de stock reçoit marque, référence, spécificités, fonction
  extensible et état pour les essais. Les valeurs natives du matériel lié sont
  consultées séparément sous contrôle des droits, sans copie automatique.
  Un NOK bloque la mise à disposition, y compris par import. Un OK ne lève
  pas un blocage physique. Une fois renseigné, l’état doit être remplacé
  explicitement. Les anciennes fiches ne sont pas reclassées.
- N14–N16. La prochaine vérification est saisie sur l’instrument et apparaît
  dans les rappels selon l’horizon choisi, y compris en retard. Catégorie
  de simulation distincte des étalonnages et certificats. Aucune date déduite.
- Q4–Q11. Registre, actions, GANTT et échéances déjà présents. Conserver
  les restrictions d’accès Q3 en attendant la validation des profils internes.

Contrôles locaux sur ce lot : 699 tests purs, 8 tests du générateur de
ratios, navigation JS de l’inventaire, compilation Python et lecture XML du
gabarit et du ZCML. Recette attendue sur site isolé : sélectionner les
nouveaux champs dans la configuration de l’en-tête, vérifier les droits,
le cycle édition/export/import et la restauration, tester les échéances
masquées et les notifications simulées. Les points FIN restent ouverts.

## Éditions COA et recette complémentaire

Le compteur technique par échantillon et langue démarre à 1 au premier
PDF définitif enregistré après installation. Les aperçus, refus et
transactions annulées ne consomment aucun numéro. Les anciens rapports
restent sans numéro. La colonne Édition COA de la liste et de l’export
montre le numéro du fichier, indépendamment de la version de transmission
déclarée D58. Décision du 18 décembre : conserver la V5 et refuser une nouvelle
édition jusqu’à décision du responsable. La version transmise déclarée
est un minimum commun aux deux langues. Le compteur de chaque langue
ne peut pas reculer si cette déclaration est modifiée. Le contrôle précède
la génération du lot entier. Ni une lecture ni le renvoi autorisé du
même fichier ne créent de version. Aucun contournement automatique.
Le compteur ne prouve ni réception client ni transmission.
Le scénario check-ci-readback.py vérifie également les contrôles HPLC,
les informations de transmission, le refus de sortie d’un matériel NOK,
la prochaine vérification et les cinq ratios natifs en environnement isolé.

## Preuves du 18 décembre 2026 et limites de réception

Le commit bfe1dee4929fdbdf909da87292f27693f1f2e684 a réussi les deux suites
[applicative](https://github.com/c-andriam/lims/actions/runs/50254600934)
et [navigateur](https://github.com/c-andriam/lims/actions/runs/50254600925).
Le job 154998221875 remplace pour cette réception le premier essai
50253831015 interrompu sur la recherche du dossier des calculs.

| Suivi | Résultat vérifié sur bfe1dee |
|---|---|
| FIN-001, FIN-004 | Les six PDF FR/EN ont deux pages chacun. Pagination, statuts, QR, Code 128, coordonnées du spécimen et conservation des archives testés. |
| FIN-002 | Téléphone natif rendu sur le spécimen. Le complément suivant teste les champs professionnels de secours sous contrôle de lecture et conserve le fax masqué dans le pied de page. |
| FIN-003 | Les six QR décodés correspondent aux URL des échantillons synthétiques. La cible HTTPS du site réel reste à vérifier sur le domaine de recette. |
| FIN-005, FIN-006 | Stock, anciennes fiches, mouvements, refus NOK, historique, échéance métrologique, sauvegarde et restauration synthétiques réussis. |
| FIN-007 | Refus des associations après décision et conservation des preuves vérifiés. Les tests supplémentaires concernent deux écritures simultanées et le changement concurrent du lot. Aucune attribution rétroactive à une partition ou à un nouvel essai. |
| FIN-008 | Les deux suites sont vertes pour cette révision. Chaque nouvelle révision est à vérifier séparément. |
| FIN-009 | Les cinq calculs SENAITE natifs, leurs dépendances, la conservation de V5 et le refus de V6 sont vérifiés en recette. Aucun mot-clé fictif n’est affecté au site réel. |

La réception du site cible nécessite le catalogue actif, les unités et limites
validées par méthode, les comptes de recette représentatifs et le domaine
HTTPS. Les rôles externes et mixtes restent cloisonnés. La réception métier
doit être effectuée par les responsables du laboratoire. Aucun envoi réel.

## Renforcement après la recette 50255464006

Les suites du commit 0898120 ont réussi, y compris les conflits ZODB
sur les associations de lot, la modification concurrente du stock et la
création simultanée de V5. Le champ de transmission déclaré V5 est protégé.
Désormais, dès qu’une édition atteint V5, le verrou s’applique à tout
l’échantillon dans les deux langues. Le téléchargement des fichiers
archivés reste soumis aux mêmes permissions.

Les contrôles de cohérence J32–J36 et la vérification sans écriture du
catalogue sont décrits dans docs/phase2/ratios-analytiques.md. Les preuves
de recette synthétique et les prérequis du site réel restent distincts.

## Relecture finale des exigences Word et Excel sur SENAITE 2.6

Voir [la grille de réception](docs/phase2/reception-26.md). Elle recense les
14 demandes du Word et 138 lignes de Feuil1, titres de sections compris.
Le code client A9/J9 est facultatif, indépendant du code interne et du lot.
La valeur, lorsqu’elle existe, participe à l’empreinte du certificat. Un
ancien échantillon sans code conserve la même empreinte. Sélectionner ce
champ dans la configuration de l’en-tête pour le retrouver dans les outils
qui utilisent cette sélection, notamment le classeur des fiches.

Pour N3, le personnel de secrétariat (LabClerk), de vérification (Verifier)
et de publication (Publisher) accède à une liste de disponibilités en lecture
seule. La consultation seule ne permet pas de rechercher un fournisseur
ou un lot, ni de consulter le journal ou de modifier les stocks. Aucun
changement des capacités des analystes et gestionnaires. Les comptes
externes et les profils internes cumulant un rôle externe restent exclus.

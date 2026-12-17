# Recette navigateur consolidée du 16 décembre 2026

## Périmètre

La version intégrée 82ed13f a été chargée dans un site neuf SENAITE 2.6.0,
profil 1016 et catalogues contrôlés par apply-profile.py. Le conteneur
senaite-phase2-recette utilise uniquement le volume senaite_phase2_recette_data
et un réseau Docker interne dédié. Aucun port publié, aucun montage de données
du laboratoire. Redémarrage automatique désactivé, 1 CPU, 1400 Mio, journaux
limités. Les ressources initiales disponibles étaient de 5,6 Go et 4,4 Gio de
mémoire. Le site est destiné à la recette fonctionnelle avec données fictives.

## Connexion

Depuis une session SSH sur le serveur de recette, contrôler que l'adresse
appartient toujours au conteneur prévu avec la commande suivante.

```sh
docker inspect senaite-phase2-recette --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'
```

Sur le poste utilisateur, ouvrir le tunnel ci-dessous si nécessaire.
Remplacer l'adresse interne si elle a changé. Fermer la session après usage.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18081:172.25.0.2:8080 srv@192.168.4.233
```

- [Tableau de bord](http://127.0.0.1:18081/senaite/trimeta-dashboard)
- [Stock et inventaire](http://127.0.0.1:18081/senaite/@@trimeta-inventory)
- [Échantillons](http://127.0.0.1:18081/senaite/samples)
- [Fiche QAT-0001](http://127.0.0.1:18081/senaite/clients/client-1/QAT-0001)
- [Feuille WS-001](http://127.0.0.1:18081/senaite/worksheets/WS-001/manage_results)

Utiliser les comptes de recette individuels. Le provisionnement crée des
identifiants aléatoires propres à cette instance, conservés hors du dépôt
dans le répertoire serveur protégé. L'administrateur distribue uniquement
l'accès nécessaire à chaque opérateur. Ne jamais utiliser les comptes réels.

## Reproduction sur un hôte de test vierge

Depuis le répertoire 2.6.0 et une révision Git validée, utiliser
`sh scripts/qualification/browser/prepare.sh /chemin/paquets`. Le dossier
des paquets de confiance doit contenir senaite.storage-2.6.0 et
senaite.databox-1.5.0 décompressés. Vérifier les sources et l'image épinglée
au préalable. Le script refuse un répertoire ou un conteneur existant.
Il archive le code de HEAD, initialise des accès de test et contrôle les
montages avant démarrage. Le compte admin est réservé à l'installation.
La préparation ne constitue pas une procédure de production.

Le démarrage Docker seul ne garantit pas la disponibilité. Vérifier le
marqueur RECETTE_READY, la disponibilité HTTP et les fiches QAT-0001 et
QAT-0002. Le script de préparation consolide les opérations effectuées sur
le serveur. Il n'a pas été réexécuté de bout en bout sur une seconde
infrastructure. Les sources externes des deux paquets restent à versionner
par empreinte avant industrialisation.

## Résultats et écarts

- Chrome avec Playwright, site en français. Les pages stock, tableau de
  bord, liste, fiche et feuille classique ont répondu. Le menu de stock
  suit le tableau de bord. La liste utilise le chemin /senaite/samples.
- La fiche synthétique est modifiable par le responsable de laboratoire.
  L'analyste voit le stock et les résultats, sans gestion des emplacements.
  Le vérificateur, le publicateur et le client se voient refuser le stock.
  Le client ne peut pas consulter la fiche test non publiée. Les refus
  Plone redirigent vers insufficient-privileges avec un HTTP final 200.
- Une erreur 500 initiale du compte client venait des rôles locaux créés
  sous forme de tuple par le générateur. La liste attendue a été mise en
  place sur le seul client fictif et dans seed.py. Le refus a été rejoué.
- À l'affectation des deux analyses, SENAITE a tenté deux transitions
  rollback_to_open alors que WS-001 était déjà ouverte. L'état open a été
  relu après réouverture de la base. Sept catalogues de langues de
  senaite.storage ont été compilés avant le redémarrage pour éviter une
  tentative de compilation sur le montage en lecture seule.
- Stock QA-ETH-001 créé à 10,5 L dans Chrome. Consommation brute 1,8 L,
  retenue 2 L, solde 8,5 L. Journal relu. Inventaire physique exporté,
  enregistré par Microsoft Excel 16.0 sous Windows et réimporté à 8,5 L.
- Deux lignes et 95 colonnes dont deux identifiants exportés depuis la
  sélection d'échantillons avec le profil LabManager. Provenances modifiées
  dans Microsoft Excel 16.0, puis lues dans un nouvel export après import.

- Avec le profil Analyst, export des deux analyses de WS-001, modification
  de Result dans Microsoft Excel 16.0, import puis réexport. Les valeurs
  1,25 et 2,50 sont relues sous la forme 1.25 et 2.50, sans soumission.

## Limites de la qualification

Ces essais ne certifient ni les habilitations de production ni tous les
formats régionaux. Restent notamment la validation scientifique de bout en
bout sur les comptes cibles, les COA provisoires et historiques, le terrain,
les profils cumulés, les coupures réseau, les charges maximales, la reprise
sur sauvegarde consolidée, le retour arrière et la réception métier.
La production reste exclue de la présente recette.

## MP02 sur la recette consolidée

Le 16 décembre 2026, les scripts backup.sh et restore.sh ont été exécutés
avec HOME et SERVICE dédiés, sur le seul volume de recette. La première
sauvegarde a validé 182 fichiers, la structure FS21 et le SHA-256. Zéro
blob courant dans cet échantillon. Restauration sur volume neuf
senaite_phase2_recette_recovery01, sans réseau. Le contrôle hors ligne
scripts/qualification/browser/check-restored.py avec QA_RESTORE=recette a
relu les deux provenances Excel, les deux résultats et leur affectation
à WS-001, les deux empreintes scientifiques ainsi que 8,5 L, la saisie
brute 1,8 et la trace de l'inventaire.

Le premier arrêt Docker par SIGTERM a nécessité SIGKILL (137) après 60 s.
La recette lance le serveur Python directement comme PID 1. L'arrêt par
SIGINT s'est terminé avec le code 0. La configuration Compose dédiée à la
recette impose désormais SIGINT. Le deuxième essai MP02 a confirmé le signal
2, le code 0 et la validation de l'archive (181 fichiers). Aucun changement
du service principal ni de ses timers. Vérifier séparément le mécanisme
d'arrêt du déploiement cible et les sauvegardes avec pièces jointes.
La relecture ci-dessus cible les valeurs du scénario documenté et exige
un volume de restauration de test distinct du site en activité.

## Accès aux commandes depuis les écrans de recette

Dans Chrome, le profil qa_labmanager voit la mention « Recette · données
fictives » et deux raccourcis sur le tableau de bord. « Stock et inventaire »
ouvre le registre, où la lecture après redémarrage donne 8,5 L pour
QA-ETH-001. « Échantillons · Exporter / Importer Excel » ouvre la liste.
Le bouton Importer de la liste affiche le formulaire de la sélection.

Sur la fiche QAT-0001, le bouton « Exporter / Importer Excel » suit
« Enregistrer ». Son activation a ouvert le volet en haut de la fiche sans
changement de page et le téléchargement de Trimeta.xlsx a réussi.
Enregistrer la fiche avant de lancer un échange. Le compte client de test
ne voit aucun des deux raccourcis et l'accès direct à la fiche non publiée
reste refusé. Le scénario natif d16-c08-native-ajax-verify.py a été rejoué,
y compris le refus de publication avant approbation et les refus après
modification. Ces tests n'autorisent pas un déploiement en production.

## D16 — COA provisoires sur la copie restaurée

Sur f20ed84, la deuxième page des deux aperçus ne portait aucune mention
de leur statut. En français, elle présentait le résultat. Désormais, le
gabarit ajoute PROVISOIRE ou PROVISIONAL dans la zone de pagination si
le modèle indique un aperçu provisoire. Aucun PDF archivé n'est réécrit.

Rejouer uniquement avec la copie synthétique restaurée, réseau désactivé,
dans le même environnement SENAITE 2.6.0 que check-restored.py. Conserver
QA_RESTORE=recette, ajouter QA_PREVIEW=recette et monter un répertoire
de sortie neuf accessible en écriture à senaite sur /evidence. Exécuter
check-restored.py via le contrôle d'instance. Sur l'hôte avec PyMuPDF,
depuis 2.6.0, lancer le contrôle suivant sur ce répertoire.

```sh
python3 scripts/qualification/browser/check-preview.py "$evidence"
```

Résultats sur QAT-0002 et RECETTE-002 le 16 décembre 2026

- Refus du contrôle d'accès pour qa_client. Génération interne par
  qa_labmanager avec annulation de la transaction en fin de test.
- Deux pages par langue. Marquage dans la zone inférieure droite et
  pagination vérifiés sur les quatre pages. Valeurs 2,50 en FR et 2.50 en EN.
- Suite run_pure.py réussie, 645 tests. L'exécution directe par unittest
  sur l'hôte sans Bika ne charge pas le module, utiliser le lanceur du projet.

Le test vérifie le texte et les coordonnées de la mention. Il ne qualifie
ni la publication finale ni les envois, ni la légitimité des anciens ARReport.
L'identité de laboratoire fictive reste non configurée. La validation visuelle
avec les coordonnées et signatures de recette reste à effectuer.

## Ergonomie du stock et des échanges — 16 décembre 2026

Les formulaires de création distinguent identification, état et stockage,
puis quantités. La fiche et le détail des quantités se déplient sur chaque
article. Le journal conserve la saisie d’origine et la quantité retenue
sous le numéro d’opération. Les observations sont facultatives.

Les consignes longues ont été retirées des commandes d’échange et des
répétitions. Enregistrer la fiche avant l’export. Pour une sélection,
conserver les mêmes échantillons du même client (50 maximum).
Utiliser le modèle exporté sans changer les lignes ou colonnes. Le CSV
est en UTF-8 avec séparateur point-virgule et colonne Resultat. Dans
Excel, saisir en texte dans les cases jaunes. Les résultats importés
restent en brouillon. Les répétitions renseignées servent au calcul
de la moyenne.

Pour les mouvements Excel (1 à 50 articles filtrés), use indique une
consommation, issue une mise à disposition et return un retour. Le
responsable peut aussi utiliser receive pour une entrée, count pour
le stock disponible constaté et retire pour une mise au rebut. Une ligne
non complétée est ignorée. Les litres sont arrondis au demi-litre le plus
proche, vers le haut en cas d’égalité. Une erreur annule le lot.

### Vérification en recette synthétique

Depuis le tableau de bord de recette ouvert sous qa_labmanager, appeler
check_inventory(page) du fichier scripts/qualification/browser/check_inventory_ui.py
avec la page Playwright Python synchrone. La fiche QA-ETH-001 et sa dernière opération doivent
être présentes sur la première page de chaque liste. Ce test ne soumet aucune opération.

- Chrome a chargé les sept vues avec succès. La largeur du contenu du stock
  reste dans son conteneur à 390, 727 et 1440 pixels. Une erreur 500 dans
  le premier rendu du mouvement a été corrigée en séparant le libellé
  et l’unité. Le test vérifie Quantité (L).
- Volets laboratoire, terrain et fiche contrôlés. Téléchargement de
  Trimeta.xlsx, ouverture depuis la sélection et refus du compte client
  vérifiés séparément. Les 645 tests du lanceur run_pure.py passent.
- Les imports avec écriture et les mouvements réels ne sont pas rejoués
  dans ce contrôle de présentation. Le rendu mobile a été vérifié par
  redimensionnement dans Chrome de bureau.

### Présentation compacte et suggestions du stock

Mesures dans Chrome au zoom par défaut sur écran large, le 16 décembre 2026.
Sur QAT-0001, le champ CodeArticle mesure 250 × 31 px et DateSampled-date
160 × 31 px. Dans le stock, les champs simples et la recherche reprennent
250 px, la famille 200 px, les dates et quantités 160 px au maximum.
Les observations sur plusieurs lignes gardent davantage de place.

Les champs libres avec propositions utilisent l’autocomplétion jQuery UI
1.12.1 fournie par le site, alimentée par les valeurs du formulaire.
En l’absence du composant ou de JavaScript, la liste du navigateur reste
disponible et sa couleur dépend alors du poste. Aucun traitement du stock
ni changement des droits.

Le test check_inventory_ui.py contrôle les sept vues aux largeurs 1840,
1440, 1024, 901, 727 et 390 px avec le jeu de recette initial. Vérifications
réussies sur les neuf colonnes et la largeur des filtres. Emplacement et
conditionnement testés par souris, flèche bas et Entrée, puis saisie libre
sans enregistrement. Les 645 tests unitaires passent. Les autres navigateurs
et les catalogues volumineux restent à qualifier.

### Consultation par rôle et gestion des emplacements

Le 16 décembre 2026, le test Chrome des sept vues aux six largeurs a été
rejoué après de nouveaux mouvements en recette. Les 8,5 L restent la
valeur historique du premier essai de restauration. Le test de consultation
compare désormais le disponible de QA-ETH-001 au dernier événement affiché
pour cette référence. Résultat constaté de 2 L, seuil atteint. Pour PIP-001,
une pièce disponible et quatre en service. Stock faible regroupe les soldes
positifs au seuil ou en dessous. Rupture correspond au solde nul.

Les détails des articles et des événements se déploient sur la largeur
du tableau. Le journal présente les quantités avant et après, les champs
modifiés et les observations enregistrées. Une absence de quantité est
affichée par un tiret. Les dates du journal restent en UTC.

Contrôles complémentaires effectués dans Chrome sur les comptes fictifs

- Responsable de laboratoire. Sélection de Placard 1 avec formulaire
  prérempli, nom en lecture seule et retrait absent car affecté. Tentative
  d’ajout de placard 1 refusée. Pour Placard 2 non affecté, ouverture de
  la confirmation sans retrait. Le jeton de modification est lié au nom
  normalisé de l’emplacement et à la révision du stock.
- Analyste. Consultation des emplacements sans formulaire de gestion.
  Consommation pour QA-ETH-001, mise à disposition et retour pour PIP-001.
- Vérificateur seul et client. Accès direct au registre refusé.
- Suite unitaire de 645 tests réussie. Les droits des autres combinaisons
  de rôles, les écritures positives du nouveau formulaire et les messages
  après succès restent à qualifier séparément. Aucun retrait effectué.

### Synthèse et suggestions communes — 16 décembre 2026

Le bandeau compte les fiches de la sélection avant pagination. Les familles
et la criticité décrivent les mêmes fiches. Stock faible regroupe les soldes
strictement positifs inférieurs ou égaux au seuil. Les ruptures correspondent
aux soldes nuls et précisent le nombre de fiches critiques concernées.

Le stock reprend désormais le rendu de field_suggestions.js des échantillons.
Cette version remplace l’autocomplétion jQuery UI précédente. Les suggestions
de type, état, conditionnement, unité et remplissage restent alimentées par
les listes du stock. Aucun appel à l’API des suggestions d’échantillons
n’est nécessaire pour ces champs. Le code article doit rester unique et
ne propose aucune valeur existante. Les champs libres demandent au navigateur
de désactiver son historique de saisie avec autocomplete="off". Sans JavaScript,
la saisie libre reste possible sans menu de suggestions.

Contrôles Chrome sur les données fictives. Même rendu pour la désignation
d’échantillon et le conditionnement, filtre sans correspondance, choix à la
souris et au clavier, Échap et saisie libre. Les sept vues ont été contrôlées
aux six largeurs. Le bandeau affiche deux fiches critiques, une au seuil,
une sous le seuil et aucune rupture. Contrôles complémentaires sur les filtres
consommables, matériel et recherche sans résultat. Suite de 645 tests réussie.
Le profil Chrome temporaire ne reproduit pas l’historique personnel d’un
navigateur ni les extensions qui imposent leur propre remplissage automatique.

### Stock.xlsx — choix du mouvement en français

Exporter un nouveau modèle. Pour chaque ligne concernée, ouvrir la liste
en G et choisir le mouvement, puis saisir la quantité en H. L’observation
en I est facultative. Laisser les trois cellules vides sur les autres
lignes. Aucun mouvement n’est présélectionné. Pour un inventaire physique,
H représente le disponible constaté. Conserver le format texte du modèle.

| Article | Analyste | Choix supplémentaires du responsable |
|---|---|---|
| Consommable | Consommation | Entrée, Inventaire physique, Réforme / rebut |
| Matériel | Mise à disposition, Retour | Entrée, Inventaire physique, Réforme / rebut |

Le serveur contrôle à nouveau le type et le rôle même après collage.
Les anciens codes restent acceptés sur un export encore valide. Toute
erreur annule le lot. Le jeton et les six colonnes protégées restent contrôlés.

Contrôles du 16 décembre 2026 sur données synthétiques

- 647 tests unitaires réussis. Scénario d16-inventory.py exécuté sous
  SENAITE 2.6.0 en réseau désactivé, transaction annulée en fin de test.
  Import en français, compatibilité avec use, restrictions de rôle,
  mouvement incompatible, annulation du lot, rejeu et concurrence vérifiés.
- Le premier test de relecture des options par openpyxl 2.6.4 a échoué.
  Le contrôle automatisé vérifie désormais directement le XML de validation
  et la protection des cellules. Microsoft Excel 16 a confirmé les listes
  déroulantes des deux profils pour PIP-001 et QA-ETH-001, le blocage
  des valeurs invalides configuré et les cellules vides autorisées.
- Les deux exports enregistrés dans Excel avec Consommation et 1 pour
  QA-ETH-001, sans observation, passent le lecteur XLSX du serveur.
  Aucun débit sur les fiches de la recette partagée. Les écritures
  ont été testées séparément dans le scénario synthétique isolé.

### Historique détaillé par article

Depuis Inventaire, Historique filtre le journal par code exact. La recherche
manuelle du journal reste partielle. Le bouton Détails affiche les valeurs
avant et après à partir des fiches mémorisées dans l’événement. Il ne lit
pas la fiche courante pour compléter une ancienne opération.

La colonne Variation mesure le changement du disponible. Dans le détail,
chaque indicateur est comparé à sa propre valeur précédente, y compris le
seuil. Une consommation augmente la consommation cumulée et diminue le
disponible. Le vert et le signe + indiquent une hausse, le rouge et le
signe − une baisse. Zéro reste neutre. Un tiret indique une donnée absente
ou une comparaison impossible, notamment lors de la création. Le fond bleu
signale les champs modifiés. Les observations de la fiche et de l’opération
sont distinctes.

Le 16 décembre 2026, contrôle visuel dans Chrome sur les données fictives.
Entrée de 4 L, consommation de 1 L et déplacement du Placard 1 au Placard 3
sans variation du disponible. Les tests unitaires couvrent aussi la création,
le changement de seuil, la mise à disposition, le retour et les unités
incompatibles. Les événements existants ne sont pas réécrits.

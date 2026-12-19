# Installation SENAITE LIMS Trimeta

Le cahier des charges est `AMELIORATIONS SENAITE LIMS.docx`. Les champs,
COA, listes, export des feuilles de travail et tableau de bord sont livrés
par `senaite.trimeta.samplefields`, déjà présent dans le dépôt.

## Prérequis et installation

Installer Podman et podman-compose (ou Docker avec Compose), GNU Make,
Python 3 et curl avec le gestionnaire de paquets de la machine. Python 2.7,
Plone et les dépendances SENAITE sont fournis par l'image 2.6.0 ; ne pas
installer ces anciennes dépendances sur l'hôte.

Un `podman-compose` installé seul est ignoré si `podman` est absent.
Avec Docker, vérifier `docker info` et `docker compose version` dans la session
qui exécutera le déploiement. Pour afficher le choix sans démarrer de service,
utiliser `make -C 2.6.0 debug`. Sur une installation neuve, on peut aussi
sélectionner explicitement Docker avec `make ENGINE=docker COMPOSE="docker compose"`.

Depuis la racine du dépôt ou depuis `2.6.0/`, sur la machine cible, lancer

```sh
make
```

**Prévoir une fenêtre de maintenance au premier lancement**, y compris sur le
serveur historique. La commande déploie les fichiers présents sur disque.
Elle valide Compose, les images, les traductions et les tests purs avant
l’arrêt. Elle installe le site neuf ou sauvegarde la base existante avant
de mettre à jour le profil. Sur le serveur historique, Docker Compose v2
est requis. Voir la procédure ci-dessous avant la première migration.

Le fichier privé `2.6.0/.private/last-healthy.json` mémorise le dernier
déploiement vérifié. À code, image, conteneur, port et volume identiques,
le serveur actif reste en marche. Un serveur arrêté est démarré. Après
un échec HTTP ou HTTPS, un seul redémarrage du service concerné est tenté.
Le contrôle HTTP attend 30 secondes à chaud (`PROBE_TIMEOUT`) ou 600 secondes
au démarrage (`READY_TIMEOUT`). Chaque contrôle HTTPS attend au maximum
45 secondes (`HTTPS_TIMEOUT`, plafonné par `READY_TIMEOUT`) et signale
la raison de l’attente. Trois échecs TLS consécutifs (curl 35 ou 60)
écourtent le contrôle. Le succès exige
une réponse du backend et la page de connexion HTTPS avec certificat vérifié.
En cas d’échec persistant, la commande retourne une erreur. Aucune
restauration automatique ne remplace les données.

Si Git signale « unable to unlink » après un ancien démarrage sous Podman,
exécuter `make fix-perms` depuis la racine (ou `make -C 2.6.0 fix-perms`
avec un ancien Makefile). Vérifier `git status --short` avant de reprendre
une mise à jour interrompue. Le déploiement automatique répare les droits de
l’extension avant de compiler les traductions puis après la réponse HTTP.

Après une interruption, `make` et `make repair-https` attendent jusqu’à cinq
secondes si le verrou est occupé. En cas de conflit, `make lock-status`
affiche les PID et noms visibles ayant ouvert le fichier. Un fichier ouvert
ne prouve pas à lui seul quel processus détient le verrou. Attendre la fin
de toute opération en cours. Ne jamais supprimer ni renommer operations.lock.

Si HTTP répond mais que la connexion par IP échoue, lancer `make repair-https`.
La commande recrée uniquement Caddy sur une instance Trimeta active, puis
vérifie le certificat et la page de connexion. Elle ne valide pas le profil.
Après une installation interrompue, relancer `make` pour finir les contrôles.
Sans nom de projet explicite, les deux commandes reconnaissent aussi un projet
local personnalisé si le conteneur senaite, son service Compose, son volume
et le montage de l’extension correspondent à ce dépôt.

Sur une machine locale sans l’adresse du laboratoire, sans configuration
explicite, `make` choisit 127.0.0.1 pour HTTPS. Adapter si besoin
`2.6.0/.env` selon le modèle `.env.example`.

`first-setup` réutilise l'image locale si elle existe, sauvegarde la base
existante avec le serveur arrêté, répare les permissions du code, exécute
les tests purs et compile les traductions. Il active le profil Trimeta ou ses mises à jour dans un conteneur
temporaire partageant le même volume, pendant que le serveur est arrêté.
La transaction n'est validée qu'après vérification de la version du profil
et des index/colonnes. Enfin, il redémarre et vérifie le serveur.

En cas d'échec de l'activation, le serveur reste arrêté et la transaction
est annulée. Consulter l'erreur et les sauvegardes avant de relancer.
Cette procédure sert aussi à mettre à jour le profil après un changement
de version. Elle évite une activation manuelle dans l'interface.

Les scripts shell sont exécutables et accessibles depuis le Makefile :

| Commande | Usage |
|---|---|
| `make first-setup` | Installation avec activation du profil |
| `make wait-ready` | Attente HTTP, délai configurable `READY_TIMEOUT` |
| `make doctor` | Diagnostic du moteur, ports, données et permissions |
| `make backup` | Sauvegarde du volume réel du conteneur |
| `make restore FILE=… CONFIRM=yes` | Restauration d'une archive |
| `make redeploy-addon` | Reconstruction du code de l'extension |
| `make fix-perms` | Récupération des droits après buildout |
| `make i18n` | Compilation des catalogues de traduction |
| `make test-pure` | Tests sans serveur |
| `make test` | Tests Plone, installer le lanceur avec `make test-setup` |

`make backup` arrête temporairement le serveur et le relance s'il était
actif. `first-setup` garde le serveur arrêté pendant la sauvegarde et
l'activation du profil.

## Paramètres à renseigner au laboratoire

Créer les contacts du laboratoire et leurs comptes pour remplir les
listes d'analystes. Renseigner les services d'analyse et leurs mots-clés
pour alimenter les colonnes du tableau de bord. Les tâches de maintenance
et de panne des équipements doivent être saisies au fil des interventions.
Voir `lot1-parametrage.md`, `lot4-coa.md`, `lot5-tableau-de-bord.md` et
`d13-export-work-sheet.md` pour les limites et les vérifications métier.

## Corrections de l'installation

- Les montages du code, de la configuration et des scripts portent le
  label partagé `:z` pour fonctionner sous Podman avec SELinux.
- La sauvegarde utilise l'image SENAITE disponible, sans dépendre d'une
  seconde image Alpine ; la sortie est écrite par l'hôte pour éviter les problèmes de labels et
  de propriétaires.
- Le profil passe à 1008, en accord avec les étapes et tests existants.
  Les fonctions manquantes des réglages pays/devise, lundi et logo ont
  été rétablies. L'étape 1005 applique aussi le registre de langue/fuseau.
- Le module de nommage des COA fournit les fonctions attendues par les
  vues et les tests : assainissement des noms et collisions sans casse
  dans les ZIP.

## Sauvegardes complètes

`make backup` arrête maintenant le serveur s'il était actif et le relance
après l'archivage. Il sauvegarde **tout `/data`**, donc l'ensemble des
objets métier dans `filestorage/Data.fs` (échantillons, clients, contacts,
configuration, résultats, équipements, rapports) et les fichiers joints
dans `blobstorage`, ainsi que les autres fichiers de ce stockage.
Une autre instance active partageant `/data` entraîne un refus.

L'archive reste `.partial` jusqu'à vérification du gzip, de la base ZODB,
du répertoire de blobs et des chemins archivés. Un fichier `.sha256`
permet de contrôler son intégrité avant restauration. `make test-backup`
teste les archives vides, incomplètes, tronquées et les chemins dangereux.

Pour restaurer, conserver le conteneur afin de résoudre son vrai stockage :

```sh
make stop
make restore FILE=backups/senaite-data-….tar.gz CONFIRM=yes
make up
make wait-ready
```

La restauration valide l'archive **avant** toute suppression et conserve
une archive de secours de la base remplacée. Les données du laboratoire
ne sont pas stockées dans le dossier `2.6.0/data` du dépôt : ce dossier
historique n'est pas le volume réellement utilisé par Compose.

Les scripts et la configuration d'exécution restent dans le dépôt ; une
archive de `/data` doit être restaurée avec la même version de SENAITE et
l'extension correspondante.

## Enregistrements des échantillons

L'extension conserve la validation native des champs obligatoires. La
vue `ajax_ar_add` est surchargée pour annuler les écritures partielles
lorsque la création multiple annonce une erreur au navigateur. SENAITE
capture ces erreurs avant la fin de la requête ; sans cette protection,
une transaction partielle pouvait être validée malgré le message d'échec.
Les trois tests `TestAtomicSampleSubmit` vérifient l'annulation sur erreur
retournée, sur exception et la conservation des écritures en cas de succès.

`custom.cfg` désactive la recette `plonesite` au démarrage : elle
réappliquait les profils SENAITE sur un site existant. La création initiale
du site se fait désormais une seule fois dans `apply-profile.py`.

Les erreurs de création restent visibles dans le bandeau et près des
champs. Le filtre natif des champs décimaux supprimait la virgule et le
signe : `12,5` devenait `125`. La ressource `numeric_fields.js` convertit
une virgule décimale en point avant ce filtre et préserve les signes.
Les séparateurs ambigus restent soumis à la validation du serveur.
`node scripts/test-numeric-fields.js` vérifie huit cas de saisie.

Le profil 1008 rétablit les actions de modification attendues par
CMFFormController pour les types Archetypes sans action `edit`. Elles
restent masquées dans les menus et protégées par la permission native.
Le champ Client des échantillons reste obligatoire à la création ; il
est exclu de la validation de `base_edit`, où aucun champ de saisie Client
n'est rendu et où le client provient du dossier parent. Cette validation
bloquait toutes les modifications, y compris l'assurance qualité.

## Accès depuis le réseau local

Utiliser `http://<IP-du-PC>:8080/senaite` depuis un appareil du même
réseau. Compose publie le port 8080 sur toutes les interfaces.
`SENAITE_HOST` dans `.env` indique cette adresse dans les messages.

Sur cette machine, le 3 octobre 2026, le Wi-Fi utilise la zone firewalld
`public` et l'adresse `192.168.43.70`. Le port 8080 est bloqué dans cette
zone. Son ouverture nécessite une authentification administrateur :

```sh
sudo firewall-cmd --zone=public --add-port=8080/tcp
sudo firewall-cmd --permanent --zone=public --add-port=8080/tcp
```

L'ouverture automatique n'a pas été effectuée : sudo demande un mot de
passe et polkit refuse l'autorisation dans la session de l'agent.
L'adresse peut changer après reconnexion au Wi-Fi ; la vérifier avec
`ip -4 -brief address`.

## Démarrage HTTPS sur le réseau du laboratoire

Sur le serveur disposant de l'adresse 192.168.4.233, après installation
initiale et configuration du profil Trimeta, lancer depuis la racine
ou depuis `2.6.0/` :

```sh
make start
```

Les configurations `compose.yml` et `compose.https.yml` sont combinées
avec deux options `-f`, compatibles avec podman-compose 1.0.6 sans
`--profile`. `make up` reste réservé au backend HTTP.
Compose démarre SENAITE et Caddy, en conservant le volume de données
existant. La commande attend une réponse HTTP 200 de la page de connexion
via HTTPS (certificat vérifié) et retourne une erreur si le délai
`READY_TIMEOUT` (600 secondes par défaut) est dépassé. Elle ne lance
ni restauration, ni migration du profil, ni suppression de volume.
Pour un site neuf, lancer directement `make`.

Adresse : https://192.168.4.233:8443/senaite/ .
Changer `LIMS_HTTPS_HOST` et `LIMS_HTTPS_PORT` dans `2.6.0/.env`
si nécessaire, ou lancer `make start HTTPS_HOST=... HTTPS_PORT=...`.
Le port HTTP historique reste inchangé. Restreindre son accès au
pare-feu si le laboratoire doit exclusivement utiliser HTTPS.

Caddy émet un certificat avec son autorité locale, conservée dans un
volume dédié. Pour éviter l'avertissement du navigateur, exporter
`make -s https-ca > lims-ca.crt` puis importer ce certificat public
dans les autorités de confiance des postes autorisés, après vérification
de sa provenance. Ne jamais distribuer la clé privée. En production,
utiliser une autorité interne approuvée par l'organisation.

Vérifier que l'IP appartient au serveur, que 8443/TCP est libre et
autorisé dans la zone firewalld appropriée, et que le moteur de
conteneurs est accessible au compte qui possède le volume existant.
Ne pas changer de compte, de moteur ou de projet Compose sans vérifier
le volume de données. Si un autre proxy utilise déjà 8443, le
démarrage échoue au lieu d'arrêter ce service. Ne pas utiliser
`make clean` ou `make fclean` pour dépanner : ces commandes détruisent
les volumes. Le pare-feu et la confiance des postes clients nécessitent
une configuration administrative initiale.

### Serveur historique Ubuntu (192.168.4.233)

Le conteneur Docker `senaite` du projet Compose `senaite`
(`/root/senaite/docker-compose.yml`) monte le volume
`senaite_senaite_data` sur `/data`. Il publie déjà le port 8080.
`make start` refuse le serveur non migré. Utiliser `make` pour le migrer. Seul le proxy
HTTPS est géré dans un projet Compose indépendant
(`lims-existing-https`), avec le réseau hôte et une écoute limitée à
l'adresse HTTPS configurée.

Après ajout de l'utilisateur administrateur au groupe docker, ouvrir
une nouvelle session (ou `newgrp docker`) et vérifier `docker info`.
Ne pas utiliser `first-setup`, `clean` ou `fclean` sur cette instance ;
une migration du code et des données exige une procédure dédiée.
`make down` arrête les deux services sans supprimer le conteneur
historique. `make start` ne nécessite pas d'interruption du backend
s'il est déjà en fonctionnement.

### Activer les améliorations sur le serveur historique

Le conteneur historique ne monte pas le code Trimeta du dépôt. Le démarrage
seul ne peut donc pas afficher les améliorations. Après accord du laboratoire
pour une interruption de service, lancer depuis la racine :

```sh
make
```

Cette opération exécute les tests purs, compile les traductions, arrête
l'ancien conteneur, sauvegarde et vérifie **le volume actif** sans restaurer
d'ancienne base, puis conserve le conteneur d'origine sous
`senaite-legacy` avec redémarrage automatique désactivé. Le nouveau projet
`lims-trimeta` utilise le même volume externe `senaite_senaite_data`
et les montages de l'extension du dépôt. Il applique le profil Trimeta
sur le site existant, contrôle les catalogues et démarre HTTPS.
Aucune création de site neuf n'est autorisée dans cette migration.
Après succès, continuer avec `make` au quotidien. La migration n'est
pas relancée à chaque démarrage.

En cas d'échec après le renommage, conserver les sauvegardes et inspecter
les logs. Ne pas démarrer `senaite-legacy` en parallèle ni relancer l'ancien
code sur la base potentiellement migrée sans procédure de retour arrière.
Cette opération doit être validée sur le serveur; elle ne constitue pas
une recette fonctionnelle des améliorations métier.

## DataBox et Storage

Le déploiement active les profils natifs DataBox 1.5.0 et Storage 2.6.0
sur le site SENAITE 2.6.0. Buildout fixe les versions dans `trimeta.cfg`.
Laisser Plone charger leurs extensions automatiquement. Un chargement
ZCML anticipé de Storage peut précéder les directives dont il dépend.

Avec le rôle de responsable de laboratoire, ouvrir les chemins suivants
après le déploiement.

| Chemin | Usage |
|---|---|
| `/senaite/databoxes` | Créer une vue par type d’objet, choisir ses filtres et colonnes, vérifier les exports CSV ou Excel |
| `/senaite/senaite_storage` | Définir les installations et contenants, puis ranger ou retirer un échantillon |
| `/senaite/@@trimeta-inventory` | Continuer à gérer les réactifs, consommables et équipements |

La procédure ne crée aucun rapport métier ni emplacement fictif.
Les anciennes localisations doivent être rapprochées du plan physique
du laboratoire avant utilisation. Vérifier avec des comptes représentatifs
la visibilité des lignes, les exports et le circuit de rangement sur une
copie de recette avant mise en service.

Le script vérifie les profils, les types, les dossiers et les transitions
`store` et `recover` avant validation de la transaction. En cas de conflit
de dossier, de profil ambigu ou de version installée plus récente, conserver
la sauvegarde et inspecter l’installation. Ne pas effacer le dossier existant.

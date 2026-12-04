# Procedure de sauvegarde et de restauration SENAITE

## Perimetre

- SENAITE 2.6.0
- Add-on Trimeta, profil 1015
- Docker et Docker Compose
- Environnement DEV/TEST

## Sauvegarde

Depuis le repertoire 2.6.0 :

    make test-backup
    make backup ENGINE=docker COMPOSE="docker compose"

La sauvegarde couvre le volume /data, la ZODB et les blobs.
SENAITE est temporairement arrete pour garantir la coherence
des donnees, puis redemarre automatiquement.

Verifier l'archive avec sha256sum -c depuis backups/.
Verifier ensuite la disponibilite HTTP et HTTPS.

## Restauration isolee

1. Identifier le volume de l'instance active.
2. Creer un volume de restauration independant.
3. Conserver le volume neuf intégralement vide et relever son nom Docker exact.
4. Creer un conteneur cible arrete, sans acces reseau.
5. Verifier explicitement son montage /data.
6. Pour un volume neuf, exécuter `scripts/restore.sh` avec `EMPTY_TARGET_VOLUME` égal au nom relevé, `SERVICE` égal au conteneur arrêté, `FILE` égal à la copie privée de l’archive, `ENGINE=docker` et `CONFIRM=yes`. La commande refuse un nom différent ou un répertoire non vide. Pour une cible existante, omettre `EMPTY_TARGET_VOLUME`.
7. Pour une cible existante, relever la sauvegarde de secours créée avant remplacement. Une extraction interrompue laisse un marqueur. Avec `RECOVER=yes`, fournir la sauvegarde de secours désignée par ce marqueur. Pour une initialisation sur volume neuf interrompue, fournir la même archive initiale. Si cette archive est défectueuse, conserver le diagnostic et reprendre sur un autre volume neuf avec une archive qualifiée.
8. Comparer les fichiers restaures avec tar en lecture seule.
9. Reproduire l'environnement logiciel et ses configurations.
10. Demarrer exclusivement sur le volume restaure.
11. Verifier les donnees, permissions et journaux historiques.

Le test realise utilise senaite-restore-test et le volume
senaite_restore_test_data, distinct du volume actif.

L'environnement logiciel a ete reproduit avec une image
locale issue du conteneur configure, des copies independantes
des configurations et de l'add-on, puis un demarrage direct
de bin/instance console sans relancer Buildout.

Cette methode est destinee a la recette technique.
Une reconstruction reproductible depuis les sources doit
egalement etre verifiee avant une migration de production.

L'acces de recette utilise un relais local sur le port 8082
et un tunnel SSH. Le conteneur conserve network=none.

## Securite

- Ne jamais restaurer sur le volume actif pendant une recette.
- Ne jamais lancer deux serveurs sur la meme ZODB.
- Ne pas publier directement le conteneur restaure.
- Conserver les archives hors du depot Git.
- Restreindre les permissions des sauvegardes.
- Conserver des copies sur un stockage independant.
- Sauvegarder separement le code et les configurations.
- Ne pas publier les images locales contenant des secrets.
- Verifier regulierement la capacite de restauration.

Toute restauration en production exige une autorisation,
une sauvegarde prealable et une procedure de retour arriere.

## Contrôles de la révision de qualification

Le validateur commun contrôle la structure des transactions FS21 et le répertoire de blobs. La sauvegarde à froid et la restauration relisent aussi les références internes et la présence des blobs courants avec la ZODB de l’image. La restauration conserve le marqueur tant que cette lecture échoue. L’accusé distant porte sur l’empreinte et la validation structurelle. Une recette applicative reste nécessaire pour contrôler les autorisations, les PDF et les résultats attendus.

Le backend historique doit être lié à `127.0.0.1:8080` avant activation des nouveaux contrôles MP01. Programmer tout changement de liaison dans une fenêtre de maintenance et vérifier ensuite le proxy HTTPS. Mesurer la durée de la lecture ZODB sur le volume cible avant d’adopter cette révision pour le cycle quotidien.

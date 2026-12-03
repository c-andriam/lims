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
3. Valider une archive anterieure et initialiser le volume cible.
4. Creer un conteneur cible arrete, sans acces reseau.
5. Verifier explicitement son montage /data.
6. Executer scripts/restore.sh avec SERVICE, FILE et CONFIRM=yes.
7. Verifier la sauvegarde de secours de la cible.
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

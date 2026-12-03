# MP02 - Secure Backup and Disaster Recovery

## Objectifs

- Sauvegarder la base ZODB et les fichiers joints.
- Garantir l'integrite SHA-256 des archives.
- Conserver une copie distante protegee.
- Permettre la restauration apres interruption.
- Automatiser les transferts et leur reprise.
- Proteger les sauvegardes contre les ecrasements.
- Limiter la consommation du stockage distant.

## Stockage local

Les archives sont conservees hors du depot Git :

    ~/.local/share/trimeta-lims/backups/

Categories :

- daily : sauvegardes quotidiennes.
- historical : sauvegardes historiques.
- isolated : sauvegardes des environnements isoles.
- before-restore : sauvegardes de secours.
- remote-recovery : archives recuperees a distance.

## Stockage distant

    /srv/backups/trimeta-lims/

- incoming : reception temporaire, limite physique de 4 Gio.
- vault : coffre protege, limite logicielle de 10 Gio.
- receipts : confirmations d'archivage SHA-256.

Reserve disque minimale distante : 15 Gio.

## Securite

- Deux cles SSH ED25519 dediees.
- Identite SSH distante verifiee.
- Transfert restreint en ecriture.
- Consultation des confirmations en lecture seule.
- Coffre inaccessible au compte de transfert.
- Validation structurelle des archives.
- Publication sans ecrasement.
- Verrouillage des operations concurrentes.
- Marqueur persistant de restauration incomplete.
- Nettoyage apres confirmation de l'integrite.

## Planification proposee

- Sauvegarde quotidienne : 02h00, heure de Madagascar.
- Reprise des transferts : toutes les 15 minutes.
- Archivage distant : toutes les 5 minutes.

Les horaires et l'activation necessitent une validation.

## Retention

- Duree locale cible : 30 jours.
- Minimum local : 7 archives.
- Suppression automatique des archives definitives desactivee.

## Validation DEV/TEST

Date : 3 decembre 2026.

- Tests globaux et protections MP01 : 462/462.
- Restauration distante : validee.
- Verification fonctionnelle : 5/5.
- Recuperation apres interruption : validee.
- Protection contre les conflits : validee.
- Nettoyage distant controle : valide.

## Deploiement

Les fichiers systemd locaux sont dans config/systemd/.
Les composants distants sont dans config/reseaux/.

Le provisionnement des comptes, des cles SSH et du stockage
distant doit etre effectue separement.

Ne jamais versionner les cles privees, mots de passe,
archives de sauvegarde ou donnees du laboratoire.

## Limites et conditions d'exploitation

- Coupure electrique reelle non testee.
- Independance physique des stockages a confirmer.
- Les controles logiciels ne remplacent pas les quotas systeme.
- Les commandes Docker directes peuvent contourner les protections.
- Les sauvegardes locales necessitent une surveillance de capacite.
- La planification n'est pas encore activee.
- Deploiement en production soumis a validation distincte.

## Configuration reseau locale

Creer /etc/trimeta-lims/backup.env avec les variables :

    TRIMETA_BACKUP_HOST=<hote_du_serveur_de_sauvegarde>
    TRIMETA_HTTPS_HOST=<hote_https_du_lims>

Permissions : 640, proprietaire root, groupe du service.

Cette configuration ne doit pas etre versionnee.

## Protection de la capacite locale

La sauvegarde planifiee exige au minimum 4 Gio disponibles.
Une mesure impossible ou invalide interdit la sauvegarde
avant tout arret du LIMS.

# MP02 — Qualification synthétique du 15 décembre 2026

## Reprise après interruption

Base 38e1384 sur 192.168.4.233, environnement de recette. Exécution depuis
2.6.0 avec un HOME temporaire créé par le scénario, un volume Docker neuf
et des conteneurs sans réseau. Aucune archive du laboratoire utilisée.

```sh
RESTORE_TEST_IMAGE=senaite/senaite@sha256:74be8f37736980d1615aed616a20562fa5326044173ea6675a28146450181ff3 sh scripts/test-restore-recovery.sh
```

Les cinq contrôles principaux réussissent sur les deux exécutions.
Le test renforcé refuse une archive privée de sa pièce jointe, reprend la
sauvegarde de secours, vérifie le retrait du marqueur, compare le SHA-256
de Data.fs et rouvre la base en lecture seule. La valeur attendue et les
octets de la pièce jointe référencée ont été relus via ZODB. Le premier
essai vérifiait uniquement le succès de la commande après ce défaut.

Les suites test-backup.py (9), test-storage-lock.py (3),
test-backup-retention.py (8), test-backup-robustness.sh (4) et
test-backup-remote-retry.sh (7) ont réussi. Le transfert est simulé.
test-receiver-mixed.sh confirme sur un récepteur jetable le traitement
de la seule archive valide. Aucune preuve de réception du cycle réel,
de restauration du coffre distant ou de reprise après coupure électrique.

## Capacité et automatisation

Exécuter `sh scripts/test-scheduled-backup.sh` depuis 2.6.0. Six cas
réussis. Le script de planification et le verrou sont réels. Les mesures
df, Docker, les validations de configuration, l'archivage et HTTPS sont
simulés. Sous 4 Gio, sur erreur de lecture, valeur inconnue ou instance
arrêtée, aucune sauvegarde ne commence. Au seuil exact et un octet
au-dessus, la sauvegarde précède le contrôle HTTPS sous verrou.
Le seuil est fixe et ne garantit pas que la prochaine archive tiendra.
La racine disposait de 6 042 984 448 octets à la mesure, soit environ
1,63 Gio au-dessus du seuil si la destination partage ce système de fichiers.
Aucune saturation réelle provoquée. Aucune rétention activée.

## Écart avec le service installé — P1 avant livraison

Sur 192.168.4.233, systemctl show trimeta-backup.service indique
/home/srv/lims/2.6.0/scripts/scheduled-backup.sh. Le dépôt de ce chemin
est à 1b5cf73. Les empreintes des trois scripts diffèrent de la recette.
Le vérificateur check-zodb-blobs.py y est absent. Comparaison reproductible
avec `git diff 1b5cf73 38e1384 -- 2.6.0/scripts` depuis la racine Git.
Le candidat ajoute le contrôle ZODB avant archivage et après extraction,
le contrôle du volume neuf et le verrou sur toute la séquence planifiée.
Les résultats de recette ne qualifient donc pas les scripts installés.
Avant livraison, intégrer ces changements ensemble, qualifier sur une
instance dédiée, prévoir un retour arrière et vérifier le premier cycle
avec reçu et restauration. Aucun remplacement effectué sur le service.

Deux timers locaux attendus selon config/systemd. Le troisième est prévu
sur le récepteur selon config/reseaux/etc/systemd/system. Son état réel
reste inconnu. Les dernières exécutions observées au début du contrôle
se terminent avec le code 0 le 15 décembre à 02 h 01 et 09 h 37 UTC+3
pour la sauvegarde et le transfert. Le code de sortie ne prouve pas
la présence d'une archive précise au coffre. Persistent=false implique
qu'un créneau quotidien manqué pendant un arrêt ne sera pas rattrapé
par ce timer. Prévoir une alerte sur l'âge de la dernière copie vérifiée.

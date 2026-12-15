# MP02 ? Qualification synth?tique du 15 d?cembre 2026

## Reprise apr?s interruption

Base 38e1384 sur 192.168.4.233, environnement de recette. Ex?cution depuis
2.6.0 avec un HOME temporaire cr?? par le sc?nario, un volume Docker neuf
et des conteneurs sans r?seau. Aucune archive du laboratoire utilis?e.

```sh
RESTORE_TEST_IMAGE=senaite/senaite@sha256:74be8f37736980d1615aed616a20562fa5326044173ea6675a28146450181ff3 sh scripts/test-restore-recovery.sh
```

Les cinq contr?les principaux r?ussissent sur les deux ex?cutions.
Le test renforc? refuse une archive priv?e de sa pi?ce jointe, reprend la
sauvegarde de secours, v?rifie le retrait du marqueur, compare le SHA-256
de Data.fs et rouvre la base en lecture seule. La valeur attendue et les
octets de la pi?ce jointe r?f?renc?e ont ?t? relus via ZODB. Le premier
essai v?rifiait uniquement le succ?s de la commande apr?s ce d?faut.

Les suites test-backup.py (9), test-storage-lock.py (3),
test-backup-retention.py (8), test-backup-robustness.sh (4) et
test-backup-remote-retry.sh (7) ont r?ussi. Le transfert est simul?.
test-receiver-mixed.sh confirme sur un r?cepteur jetable le traitement
de la seule archive valide. Aucune preuve de r?ception du cycle r?el,
de restauration du coffre distant ou de reprise apr?s coupure ?lectrique.

## Capacit? et automatisation

Ex?cuter `sh scripts/test-scheduled-backup.sh` depuis 2.6.0. Six cas
r?ussis. Le script de planification et le verrou sont r?els. Les mesures
df, Docker, les validations de configuration, l'archivage et HTTPS sont
simul?s. Sous 4 Gio, sur erreur de lecture, valeur inconnue ou instance
arr?t?e, aucune sauvegarde ne commence. Au seuil exact et un octet
au-dessus, la sauvegarde pr?c?de le contr?le HTTPS sous verrou.
Le seuil est fixe et ne garantit pas que la prochaine archive tiendra.
La racine disposait de 6 042 984 448 octets ? la mesure, soit environ
1,63 Gio au-dessus du seuil si la destination partage ce syst?me de fichiers.
Aucune saturation r?elle provoqu?e. Aucune r?tention activ?e.

## ?cart avec le service install? ? P1 avant livraison

Sur 192.168.4.233, systemctl show trimeta-backup.service indique
/home/srv/lims/2.6.0/scripts/scheduled-backup.sh. Le d?p?t de ce chemin
est ? 1b5cf73. Les empreintes des trois scripts diff?rent de la recette.
Le v?rificateur check-zodb-blobs.py y est absent. Comparaison reproductible
avec `git diff 1b5cf73 38e1384 -- 2.6.0/scripts` depuis la racine Git.
Le candidat ajoute le contr?le ZODB avant archivage et apr?s extraction,
le contr?le du volume neuf et le verrou sur toute la s?quence planifi?e.
Les r?sultats de recette ne qualifient donc pas les scripts install?s.
Avant livraison, int?grer ces changements ensemble, qualifier sur une
instance d?di?e, pr?voir un retour arri?re et v?rifier le premier cycle
avec re?u et restauration. Aucun remplacement effectu? sur le service.

Deux timers locaux attendus selon config/systemd. Le troisi?me est pr?vu
sur le r?cepteur selon config/reseaux/etc/systemd/system. Son ?tat r?el
reste inconnu. Les derni?res ex?cutions observ?es au d?but du contr?le
se terminent avec le code 0 le 15 d?cembre ? 02 h 01 et 09 h 37 UTC+3
pour la sauvegarde et le transfert. Le code de sortie ne prouve pas
la pr?sence d'une archive pr?cise au coffre. Persistent=false implique
qu'un cr?neau quotidien manqu? pendant un arr?t ne sera pas rattrap?
par ce timer. Pr?voir une alerte sur l'?ge de la derni?re copie v?rifi?e.

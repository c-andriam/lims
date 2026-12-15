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

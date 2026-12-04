#!/bin/sh
# Lot mixte dans un conteneur jetable, sans reseau ni volume du laboratoire.
set -eu
cd "$(dirname "$0")/.."
docker run --rm -i --network none \
    --tmpfs /srv/backups/trimeta-lims:size=16g,nodev,nosuid \
    --tmpfs /srv/backups/trimeta-lims/incoming:size=4m,nodev,nosuid \
    -v "$PWD/config/reseaux/usr/local/sbin:/usr/local/sbin:ro" \
    -v "$PWD/scripts/test-filestorage-fixture.py:/fixture.py:ro" \
    python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 /bin/sh -eu <<'CHECK'
test -x /usr/bin/python3 || ln -s /usr/local/bin/python3 /usr/bin/python3
useradd --no-create-home lims-backup
cd /srv/backups/trimeta-lims
mkdir -m 700 vault receipts
touch .incoming.lock
mkdir -p /tmp/data/filestorage /tmp/data/blobstorage
python3 /fixture.py /tmp/data/filestorage/Data.fs synthetic
good=senaite-data-20260101-000000-1.tar.gz
bad=senaite-data-20260101-000000-2.tar.gz
cd incoming
tar czf "$good" -C /tmp/data .
printf 'invalid archive' > "$bad"
for name in "$good" "$bad"; do
    sha256sum "$name" > "$name.sha256"
    chmod 600 "$name" "$name.sha256"
    chown lims-backup "$name" "$name.sha256"
done
if /usr/local/sbin/trimeta-backup-receiver; then exit 1; fi
/usr/local/sbin/trimeta-backup-cleanup --apply
test -f "../vault/$good/$good"
test -f "../receipts/$good.sha256"
test ! -e "$good"
test ! -e "$good.sha256"
test -f "$bad"
test -f "$bad.sha256"
test ! -e "../receipts/$bad.sha256"
echo "Lot mixte : archive saine acquittee et nettoyee, archive invalide signalee."
CHECK

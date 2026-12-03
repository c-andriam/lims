#!/bin/sh
set -eu
umask 077

KEY="$HOME/.ssh/trimeta-receipts-ed25519"
KNOWN_HOSTS="$HOME/.ssh/trimeta-backup-known-hosts"
: "${TRIMETA_BACKUP_HOST:?Hote distant requis}"

case "$TRIMETA_BACKUP_HOST" in
    ''|-*|*[!a-zA-Z0-9.-]*) exit 1 ;;
esac

REMOTE="lims-backup@$TRIMETA_BACKUP_HOST"

test "$#" -eq 1
test -d "$1"
test ! -L "$1"
test -O "$1"
test "$(stat -c %a "$1")" = 700

for FILE in "$KEY" "$KNOWN_HOSTS"
do
    test -f "$FILE"
    test ! -L "$FILE"
    test -O "$FILE"
    test "$(stat -c %a "$FILE")" = 600
done

SSH="ssh -F /dev/null \
-i $KEY \
-o IdentitiesOnly=yes \
-o BatchMode=yes \
-o StrictHostKeyChecking=yes \
-o HostKeyAlgorithms=ssh-ed25519 \
-o GlobalKnownHostsFile=/dev/null \
-o UserKnownHostsFile=$KNOWN_HOSTS \
-o ConnectTimeout=10"

rsync -rt \
    --include='senaite-data-*.tar.gz.sha256' \
    --exclude='*' \
    -e "$SSH" \
    "$REMOTE:./" "$1/"

echo "Accuses distants recuperes : OK"

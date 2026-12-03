#!/bin/sh
set -eu
umask 077

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

ROOT="$HOME/.local/share/trimeta-lims/backups"
KEY="$HOME/.ssh/trimeta-backup-ed25519"
KNOWN_HOSTS="$HOME/.ssh/trimeta-backup-known-hosts"
: "${TRIMETA_BACKUP_HOST:?Hote distant requis}"

case "$TRIMETA_BACKUP_HOST" in
    ''|-*|*[!a-zA-Z0-9.-]*) exit 1 ;;
esac

REMOTE="lims-backup@$TRIMETA_BACKUP_HOST"

fail()
{
    echo "ERREUR : $1" >&2
    exit 1
}

[ "$#" -eq 1 ] ||
    fail "Une archive est requise."

[ -f "$1" ] && [ ! -L "$1" ] ||
    fail "Archive reguliere requise."

ARCHIVE=$(realpath -e "$1")
NAME=$(basename "$ARCHIVE")

case "$ARCHIVE" in
    "$ROOT/"*) ;;
    *) fail "Archive hors stockage autorise." ;;
esac

printf '%s\n' "$NAME" |
    grep -Eq '^senaite-data-[0-9]{8}-[0-9]{6}-[0-9]+\.tar\.gz$' ||
    fail "Nom archive invalide."

for FILE in "$ARCHIVE" "$ARCHIVE.sha256" "$KEY" "$KNOWN_HOSTS"
do
    [ -f "$FILE" ] && [ ! -L "$FILE" ] ||
        fail "Fichier requis absent ou invalide."

    [ -O "$FILE" ] ||
        fail "Proprietaire non conforme."

    [ "$(stat -c %a "$FILE")" = 600 ] ||
        fail "Permissions 600 requises."
done

# Verification exacte de l'empreinte.
(
    cd "$(dirname "$ARCHIVE")"

    sha256sum "$NAME" |
        cmp -s - "$NAME.sha256"
) || fail "Empreinte SHA-256 invalide."

python3 "$SCRIPT_DIR/validate-backup.py" "$ARCHIVE"

echo "Validation locale : OK"

SSH="ssh -F /dev/null \
-i $KEY \
-o IdentitiesOnly=yes \
-o BatchMode=yes \
-o StrictHostKeyChecking=yes \
-o HostKeyAlgorithms=ssh-ed25519 \
-o GlobalKnownHostsFile=/dev/null \
-o UserKnownHostsFile=$KNOWN_HOSTS \
-o ConnectTimeout=10"

rsync -rtv --checksum --chmod=F600,D700 \
    -e "$SSH" \
    "$ARCHIVE" "$ARCHIVE.sha256" \
    "$REMOTE:./"

echo "Transfert distant : OK"
echo "Archive transmise : $NAME"

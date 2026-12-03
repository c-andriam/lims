#!/bin/sh
set -eu
umask 077

test "$(hostname)" = senaite

SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

TEMP=$(mktemp -d)
TOKEN=$(basename "$TEMP" | tr -cd 'a-zA-Z0-9')

TARGET="mp02-recovery-test-$TOKEN"
VOLUME="mp02-recovery-data-$TOKEN"

cleanup()
{
    docker rm -f "$TARGET" >/dev/null 2>&1 || true
    docker volume rm "$VOLUME" >/dev/null 2>&1 || true
    rm -rf -- "$TEMP"
}

trap cleanup EXIT

export HOME="$TEMP/home"
export ENGINE=docker
export SERVICE="$TARGET"

mkdir -m 700 "$HOME"

IMAGE=$(docker inspect -f '{{.Image}}' senaite-mp01-rehearsal)

# Creer deux archives valides contenant des donnees fictives.
mkdir -p "$TEMP/data/filestorage"
mkdir -p "$TEMP/data/blobstorage"

printf 'FS21original-data' > "$TEMP/data/filestorage/Data.fs"
printf 'original-blob' > "$TEMP/data/blobstorage/test"

tar czf "$TEMP/original.tar.gz" -C "$TEMP/data" .

printf 'FS21modified-data' > "$TEMP/data/filestorage/Data.fs"

tar czf "$TEMP/modified.tar.gz" -C "$TEMP/data" .

(
    cd "$TEMP"
    sha256sum modified.tar.gz > modified.tar.gz.sha256
)

docker volume create "$VOLUME" >/dev/null

docker create \
    --name "$TARGET" \
    --network none \
    --mount "type=volume,source=$VOLUME,target=/data,volume-nocopy" \
    --entrypoint /bin/sh \
    "$IMAGE" -c true >/dev/null

# Initialiser uniquement le volume temporaire.
docker run --rm -i --network none \
    --volumes-from "$TARGET" \
    --entrypoint /bin/tar "$IMAGE" \
    xzf - -C /data < "$TEMP/original.tar.gz"

# Creer une veritable sauvegarde de secours.
BACKUP_DIR="$HOME/.local/share/trimeta-lims/backups/before-restore/$TARGET"

BACKUP_DIR="$BACKUP_DIR" sh "$SOURCE/backup.sh"

set -- "$BACKUP_DIR"/*.tar.gz

test "$#" -eq 1
test -f "$1"

SAFETY="$1"

RECORD=$(cat "$SAFETY.sha256")

expect_failure()
{
    EXPECTED="$1"
    shift

    if OUTPUT=$("$@" 2>&1); then
        echo "ECHEC : operation acceptee"
        exit 1
    fi

    printf '%s\n' "$OUTPUT" | grep -F "$EXPECTED"
}

# H04.3 - Recuperation sans marqueur.
expect_failure \
    "marqueur de recuperation invalide" \
    env RECOVER=yes CONFIRM=yes FILE="$SAFETY" \
    sh "$SOURCE/restore.sh"

echo "H04.3 - Recuperation sans marqueur refusee : OK"

# Extraire le moteur reel de restauration.
BODY=$(python3 - "$SOURCE/restore-core.sh" <<'PY'
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_text()
start = """--entrypoint /bin/sh "$IMAGE" -eu -c '"""
end = "\n    ' trimeta-restore"

assert source.count(start) == 1
assert source.count(end) == 1

print(source.split(start, 1)[1].split(end, 1)[0])
PY
)

# Simuler une interruption de l'extraction.
printf 'invalid gzip archive' > "$TEMP/interrupted.tar.gz"

if docker run --rm -i --network none \
    --volumes-from "$TARGET" \
    --entrypoint /bin/sh "$IMAGE" \
    -eu -c "$BODY" trimeta-restore no "$RECORD" \
    < "$TEMP/interrupted.tar.gz"
then
    echo "ECHEC : archive invalide acceptee"
    exit 1
fi

ACTUAL=$(docker run --rm --network none \
    --volumes-from "$TARGET:ro" \
    --entrypoint /bin/cat "$IMAGE" \
    /data/.trimeta-restore-in-progress)

test "$ACTUAL" = "$RECORD"

echo "Marqueur persistant et empreinte : OK"

# Revalider les protections avec le nouveau marqueur.
expect_failure \
    "restauration incomplete. Demarrage interdit." \
    docker run --rm --network none \
    --volumes-from "$TARGET" \
    --mount "type=bind,source=$SOURCE/secure-entrypoint.sh,target=/tmp/entrypoint.sh,readonly" \
    --entrypoint /bin/sh "$IMAGE" /tmp/entrypoint.sh

expect_failure \
    "restauration incomplete. Sauvegarde interdite." \
    sh "$SOURCE/backup.sh"

echo "Protections du nouveau marqueur : OK"

# H04.4 - Archive valide mais incorrecte.
expect_failure \
    "sauvegarde de secours non conforme" \
    env RECOVER=yes CONFIRM=yes FILE="$TEMP/modified.tar.gz" \
    sh "$SOURCE/restore.sh"

echo "H04.4 - Mauvaise sauvegarde refusee : OK"

# H04.5 - Recuperation avec la sauvegarde de secours.
RECOVER=yes CONFIRM=yes FILE="$SAFETY" \
    sh "$SOURCE/restore.sh"

docker run --rm --network none \
    --volumes-from "$TARGET:ro" \
    --entrypoint /bin/sh "$IMAGE" -eu -c '
        test "$(cat /data/filestorage/Data.fs)" = FS21original-data
        test "$(cat /data/blobstorage/test)" = original-blob
    '

echo "H04.5 - Donnees originales recuperees : OK"

# H04.6 - Suppression du marqueur.
docker run --rm --network none \
    --volumes-from "$TARGET:ro" \
    --entrypoint /bin/sh "$IMAGE" -eu -c '
        test ! -e /data/.trimeta-restore-in-progress
        test ! -L /data/.trimeta-restore-in-progress
    '

echo "H04.6 - Marqueur retire : OK"

# H04.6 bis - Nouvelle restauration normale.
RECOVER=no CONFIRM=yes FILE="$TEMP/modified.tar.gz" \
    sh "$SOURCE/restore.sh"

docker run --rm --network none \
    --volumes-from "$TARGET:ro" \
    --entrypoint /bin/sh "$IMAGE" -eu -c '
        test "$(cat /data/filestorage/Data.fs)" = FS21modified-data
        test ! -e /data/.trimeta-restore-in-progress
        test ! -L /data/.trimeta-restore-in-progress
    '

echo "H04.6 bis - Restauration normale : OK"

echo "MP02-H04 - 5/5 tests principaux valides"

#!/bin/sh
set -eu
umask 077

if [ -z "${RESTORE_TEST_IMAGE:-}" ]; then
    test "$(hostname)" = senaite
fi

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

IMAGE=${RESTORE_TEST_IMAGE:-$(docker inspect -f '{{.Image}}' senaite-mp01-rehearsal)}

# Creer deux archives valides contenant des donnees fictives.
fixture()
{
    name="$1"
    docker run --rm -i --network none --read-only --tmpfs /data --tmpfs /tmp \
        --entrypoint /home/senaite/senaitelims/bin/zopepy "$IMAGE" /dev/stdin "$name" \
        > "$TEMP/$name.tar.gz" <<'PYFIXTURE'
import os, sys, tarfile, transaction
from ZODB import DB
from ZODB.FileStorage import FileStorage
from ZODB.blob import Blob
os.mkdir("/data/filestorage")
db = DB(FileStorage("/data/filestorage/Data.fs", blob_dir="/data/blobstorage"))
connection = db.open()
root = connection.root()
root["description"] = sys.argv[1]
root["attachment"] = Blob(b"synthetic attachment")
transaction.commit()
connection.close()
db.close()
with tarfile.open(fileobj=sys.stdout, mode="w|gz") as archive:
    archive.add("/data", arcname=".")
PYFIXTURE
}

fixture original
fixture modified
ORIGINAL_HASH=$(tar xOzf "$TEMP/original.tar.gz" ./filestorage/Data.fs | sha256sum | cut -d " " -f 1)
MODIFIED_HASH=$(tar xOzf "$TEMP/modified.tar.gz" ./filestorage/Data.fs | sha256sum | cut -d " " -f 1)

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

# Reprise sur volume neuf depuis une archive synthetique.
(cd "$TEMP" && sha256sum original.tar.gz > original.tar.gz.sha256)
if EMPTY_TARGET_VOLUME=incorrect CONFIRM=yes FILE="$TEMP/original.tar.gz" sh "$SOURCE/restore.sh"; then
    echo "ECHEC : mauvais volume accepte" >&2
    exit 1
fi
EMPTY_TARGET_VOLUME="$VOLUME" CONFIRM=yes FILE="$TEMP/original.tar.gz" sh "$SOURCE/restore.sh"
if EMPTY_TARGET_VOLUME="$VOLUME" CONFIRM=yes FILE="$TEMP/modified.tar.gz" sh "$SOURCE/restore.sh"; then
    echo "ECHEC : volume non vide accepte" >&2
    exit 1
fi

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
        test "$(sha256sum /data/filestorage/Data.fs | cut -d " " -f 1)" = "$1"
        test "$(cat "$(find /data/blobstorage -name "*.blob" -print -quit)")" = "synthetic attachment"
    ' verify "$ORIGINAL_HASH"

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
        test "$(sha256sum /data/filestorage/Data.fs | cut -d " " -f 1)" = "$1"
        test ! -e /data/.trimeta-restore-in-progress
        test ! -L /data/.trimeta-restore-in-progress
    ' verify "$MODIFIED_HASH"

echo "H04.6 bis - Restauration normale : OK"

# Archive structurellement valide dont le blob courant manque.
python3 - "$TEMP" <<'PYBLOB'
import sys
import tarfile
from pathlib import Path

root = Path(sys.argv[1])
with tarfile.open(root / "modified.tar.gz") as source, tarfile.open(
        root / "missing.tar.gz", "w:gz") as destination:
    for entry in source:
        if not entry.name.endswith(".blob"):
            destination.addfile(entry, source.extractfile(entry) if entry.isfile() else None)
PYBLOB
(cd "$TEMP" && sha256sum missing.tar.gz > missing.tar.gz.sha256)
expect_failure "Blob reference absent" env CONFIRM=yes FILE="$TEMP/missing.tar.gz" sh "$SOURCE/restore.sh"
record=$(docker run --rm --network none --volumes-from "$TARGET:ro" --entrypoint /bin/cat \
    "$IMAGE" /data/.trimeta-restore-in-progress)
rescue="${record#*  }"
RECOVER=yes CONFIRM=yes FILE="$BACKUP_DIR/$rescue" sh "$SOURCE/restore.sh"
# Ne pas se limiter au code retour de restore.sh. Relire le contenu via ZODB.
docker run --rm -i --network none --read-only --tmpfs /tmp \
    --volumes-from "$TARGET:ro" \
    --entrypoint /home/senaite/senaitelims/bin/zopepy "$IMAGE" /dev/stdin "$MODIFIED_HASH" <<'PYVERIFY'
import hashlib
import os
import sys
import transaction
from ZODB import DB
from ZODB.FileStorage import FileStorage

path = "/data/filestorage/Data.fs"
if os.path.lexists("/data/.trimeta-restore-in-progress"):
    raise RuntimeError("Recovery marker remains")
with open(path, "rb") as data:
    if hashlib.sha256(data.read()).hexdigest() != sys.argv[1]:
        raise RuntimeError("Wrong recovered database")
db = DB(FileStorage(path, blob_dir="/data/blobstorage", read_only=True))
conn = db.open()
try:
    if conn.root()["description"] != "modified":
        raise RuntimeError("Wrong recovered record")
    with conn.root()["attachment"].open("r") as blob:
        if blob.read() != b"synthetic attachment":
            raise RuntimeError("Wrong recovered attachment")
finally:
    transaction.abort()
    conn.close()
    db.close()
PYVERIFY
echo "Blob manquant refuse et sauvegarde de secours restauree : OK"
echo "MP02-H04 - 5/5 tests principaux valides"

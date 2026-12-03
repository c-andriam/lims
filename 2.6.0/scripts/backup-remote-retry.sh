#!/bin/sh
set -eu
umask 077

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

DAILY="$HOME/.local/share/trimeta-lims/backups/daily"

test -d "$DAILY"
test ! -L "$DAILY"
test -O "$DAILY"
test "$(stat -c %a "$DAILY")" = 700

RECEIPTS=$(mktemp -d)
trap 'rm -rf -- "$RECEIPTS"' EXIT
trap 'exit 1' HUP INT TERM

sh "$SCRIPT_DIR/backup-remote-receipts.sh" "$RECEIPTS"

SUCCESS=0
FAILED=0
CONFIRMED=0

for ARCHIVE in "$DAILY"/senaite-data-*.tar.gz
do
    [ -e "$ARCHIVE" ] || [ -L "$ARCHIVE" ] || continue

    NAME=$(basename "$ARCHIVE")

    if [ ! -f "$ARCHIVE" ] ||
       [ -L "$ARCHIVE" ] ||
       [ ! -f "$ARCHIVE.sha256" ] ||
       [ -L "$ARCHIVE.sha256" ]; then

        echo "Archive incomplete : $ARCHIVE" >&2
        FAILED=$((FAILED + 1))
        continue
    fi

    RECEIPT="$RECEIPTS/$NAME.sha256"

    if [ -e "$RECEIPT" ] || [ -L "$RECEIPT" ]; then

        if [ ! -f "$RECEIPT" ] ||
           [ -L "$RECEIPT" ] ||
           ! cmp -s "$ARCHIVE.sha256" "$RECEIPT"; then

            echo "Conflit avec le coffre : $NAME" >&2
            FAILED=$((FAILED + 1))
            continue
        fi

        if ! (
            cd "$DAILY"
            ACTUAL=$(sha256sum "$NAME") &&
                printf '%s\n' "$ACTUAL" |
                cmp -s - "$RECEIPT"
        ); then

            echo "Archive locale corrompue : $NAME" >&2
            FAILED=$((FAILED + 1))
            continue
        fi

        echo "Archivage distant confirme : $NAME"
        CONFIRMED=$((CONFIRMED + 1))
        continue
    fi

    if sh "$SCRIPT_DIR/backup-remote.sh" "$ARCHIVE"; then
        SUCCESS=$((SUCCESS + 1))
    else
        FAILED=$((FAILED + 1))
    fi
done

echo "Archives deja confirmees : $CONFIRMED"
echo "Transferts reussis : $SUCCESS"
echo "Erreurs : $FAILED"

test "$FAILED" -eq 0

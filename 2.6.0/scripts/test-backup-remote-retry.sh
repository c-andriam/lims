#!/bin/sh
set -eu
umask 077

SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

TEMP=$(mktemp -d)
trap 'rm -rf -- "$TEMP"' EXIT

export HOME="$TEMP/home"

DAILY="$HOME/.local/share/trimeta-lims/backups/daily"
REMOTE="$HOME/remote-receipts"

mkdir -p "$DAILY" "$REMOTE" "$TEMP/scripts"

cp "$SOURCE/backup-remote-retry.sh" "$TEMP/scripts/"

FILE=senaite-data-20261203-000000-1.tar.gz

printf 'Synthetic archive data\n' > "$DAILY/$FILE"

(
    cd "$DAILY"
    sha256sum "$FILE" > "$FILE.sha256"
)

cat > "$TEMP/scripts/backup-remote-receipts.sh" <<'MOCK'
#!/bin/sh
set -eu

test ! -e "$HOME/network-failure"

for FILE in "$HOME/remote-receipts"/*.sha256
do
    [ -f "$FILE" ] || continue
    cp "$FILE" "$1/"
done
MOCK

cat > "$TEMP/scripts/backup-remote.sh" <<'MOCK'
#!/bin/sh
set -eu

echo "$(basename "$1")" >> "$HOME/events"

test ! -e "$HOME/transfer-failure"
MOCK

retry()
{
    sh "$TEMP/scripts/backup-remote-retry.sh"
}

expect_failure()
{
    if retry; then
        echo "ECHEC : operation acceptee"
        exit 1
    fi
}

: > "$HOME/events"

# 1. Indisponibilite du serveur distant.
touch "$HOME/network-failure"

expect_failure

test ! -s "$HOME/events"
test -f "$DAILY/$FILE"
test -f "$DAILY/$FILE.sha256"

echo "H13.1.1 - Panne reseau detectee : OK"

rm "$HOME/network-failure"

# 2. Echec du transfert.
touch "$HOME/transfer-failure"

expect_failure

test -f "$DAILY/$FILE"
test -f "$DAILY/$FILE.sha256"

echo "H13.1.2 - Sauvegarde locale conservee : OK"

rm "$HOME/transfer-failure"

# 3. Reprise apres panne.
: > "$HOME/events"

retry

test "$(wc -l < "$HOME/events")" -eq 1

echo "H13.1.3 - Reprise du transfert : OK"

# 4. Archive deja protegee.
cp "$DAILY/$FILE.sha256" "$REMOTE/"

: > "$HOME/events"

retry

test ! -s "$HOME/events"

echo "H13.1.4 - Retransfert evite : OK"

# 5. Conflit avec le coffre.
printf 'invalid receipt\n' > "$REMOTE/$FILE.sha256"

expect_failure

test ! -s "$HOME/events"

echo "H13.1.5 - Conflit distant detecte : OK"

cp "$DAILY/$FILE.sha256" "$REMOTE/"

# 6. Corruption locale.
cp "$DAILY/$FILE" "$TEMP/original"

printf 'corruption\n' >> "$DAILY/$FILE"

expect_failure

test ! -s "$HOME/events"

echo "H13.1.6 - Corruption locale detectee : OK"

cp "$TEMP/original" "$DAILY/$FILE"

# 7. Archive incomplete.
rm "$DAILY/$FILE.sha256"

expect_failure

test ! -s "$HOME/events"

echo "H13.1.7 - Archive incomplete refusee : OK"

echo "MP02-H13.1 - 7/7 tests valides"

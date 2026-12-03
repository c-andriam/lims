#!/bin/sh
set -eu
umask 077

MARKER=/data/.trimeta-restore-in-progress

if [ -e "$MARKER" ] || [ -L "$MARKER" ]; then
    echo "ERREUR : restauration incomplete. Demarrage interdit." >&2
    exit 1
fi

# Refuser une version officielle non validee.
printf '%s  %s\n' \
    '00eef8accd2aa39f67f089179012a6df0387cb03361863dc6f4c70b796d8112a' \
    '/docker-entrypoint.sh' | sha256sum -c - >/dev/null || {
        echo "ERREUR : entrypoint officiel incompatible." >&2
        exit 1
    }

BASE=/home/senaite/senaitelims
SECRET_FILE=/opt/trimeta-private/bootstrap-password

if [ ! -r "$SECRET_FILE" ]; then
    echo "ERREUR : secret local inaccessible." >&2
    exit 1
fi

secret=$(cat "$SECRET_FILE")

case "$secret" in
    ''|*[!0123456789abcdef]*)
        echo "ERREUR : format du secret invalide." >&2
        exit 1
        ;;
esac

if [ "${#secret}" -ne 64 ]; then
    echo "ERREUR : longueur du secret invalide." >&2
    exit 1
fi

install -o senaite -g senaite -m 644 \
    /opt/trimeta-config/trimeta.cfg \
    "$BASE/trimeta.cfg"

temporary=$(mktemp "$BASE/.custom.cfg.XXXXXX")

trap 'rm -f "$temporary"' EXIT

{
    printf '[buildout]\n'
    printf 'extends = trimeta.cfg\n'
    printf 'user = admin:%s\n' "$secret"
} > "$temporary"

unset secret

chown senaite:senaite "$temporary"
chmod 600 "$temporary"

mv -f "$temporary" "$BASE/custom.cfg"

trap - EXIT

echo "Configuration securisee : OK"

# Adapter en memoire le script officiel valide.
official=$(awk '
    /^# ZEO Server$/ {
        print "/bin/sh /opt/trimeta-scripts/protect-bootstrap-files.sh"
    }
    { print }
' /docker-entrypoint.sh)

exec /bin/bash -c "$official" /docker-entrypoint.sh "$@"

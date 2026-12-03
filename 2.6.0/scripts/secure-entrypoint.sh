#!/bin/sh
set -eu
umask 077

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

exec /docker-entrypoint.sh "$@"

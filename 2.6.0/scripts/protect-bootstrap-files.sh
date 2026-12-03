#!/bin/sh
set -eu

BASE=/home/senaite/senaitelims
OWNER="$(id -u senaite):$(id -g senaite)"

protect()
{
    path="$1"

    if [ -L "$path" ] || [ ! -f "$path" ]; then
        echo "ERREUR : fichier sensible non conforme." >&2
        exit 1
    fi

    chown "$OWNER" "$path"
    chmod 600 "$path"

    test "$(stat -c '%a %u:%g' "$path")" = "600 $OWNER"
}

protect "$BASE/custom.cfg"
protect "$BASE/.installed.cfg"

for path in \
    "$BASE/parts/instance/inituser" \
    "$BASE/parts/instance/access"
do
    if [ -e "$path" ] || [ -L "$path" ]; then
        protect "$path"
    fi
done

echo "Protection des fichiers Buildout : OK"

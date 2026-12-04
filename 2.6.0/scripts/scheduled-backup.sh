#!/bin/sh
set -eu
umask 077

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

if [ "${1:-}" != --locked ]; then
    exec sh "$SCRIPT_DIR/with-storage-lock.sh" sh "$0" --locked
fi
sh "$SCRIPT_DIR/with-storage-lock.sh" --assert-held

cd "$SCRIPT_DIR/.."

export ENGINE=docker
export SERVICE=senaite

: "${TRIMETA_HTTPS_HOST:?Hote HTTPS requis}"

# Refuser une configuration inattendue.
sh scripts/existing-senaite.sh check

# Ne pas intervenir sur une instance arretee pour maintenance.
if [ "$(docker inspect senaite \
    --format '{{.State.Running}}')" != true ]; then

    echo "ERREUR : instance arretee, sauvegarde suspendue." >&2
    exit 1
fi

# Verifier la capacite avant tout arret du LIMS.
BACKUP_ROOT="$HOME/.local/share/trimeta-lims/backups"
MIN_FREE=4294967296

if ! DISK_INFO=$(df -B1 --output=avail "$BACKUP_ROOT"); then
    echo "ERREUR : mesure espace disque impossible." >&2
    exit 1
fi

AVAILABLE=$(printf '%s\n' "$DISK_INFO" | tail -1 | tr -d '[:space:]')

case "$AVAILABLE" in
    ''|*[!0-9]*)
        echo "ERREUR : capacite disque invalide." >&2
        exit 1
        ;;
esac

if ! [ "$AVAILABLE" -ge "$MIN_FREE" ]; then
    echo "ERREUR : espace disque insuffisant." >&2
    exit 1
fi

sh scripts/backup.sh

# Confirmer le retour en service.
HTTPS_HOST="${TRIMETA_HTTPS_HOST}" \
HTTPS_PORT="${HTTPS_PORT:-8443}" \
sh scripts/wait-https.sh

echo "Sauvegarde planifiee et disponibilite : OK"

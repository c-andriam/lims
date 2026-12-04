#!/bin/sh
# Archive tout /data: tous les objets ZODB et les fichiers joints (blobs).
set -eu
umask 077
: "${ENGINE:?Moteur requis}"
SERVICE="${SERVICE:-senaite}"
case "$SERVICE" in
    ''|.|..|*[!a-zA-Z0-9_.-]*)
        echo "ERREUR : nom de conteneur invalide." >&2
        exit 1
        ;;
esac

BACKUP_ROOT="$HOME/.local/share/trimeta-lims/backups"

if [ "$SERVICE" = senaite ]; then
    DEFAULT_DIR="$BACKUP_ROOT/daily"
else
    DEFAULT_DIR="$BACKUP_ROOT/isolated/$SERVICE"
fi

BACKUP_DIR="${BACKUP_DIR:-$DEFAULT_DIR}"
IMAGE="${IMAGE:-$("$ENGINE" inspect -f '{{.Image}}' "$SERVICE")}"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

. "$SCRIPT_DIR/storage-helper.sh"

storage_helper_absent || exit 1
PYTHON="${PYTHON:-python3}"

SOURCE=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' "$SERVICE")
[ -n "$SOURCE" ] || { echo 'ERREUR: aucun stockage /data' >&2; exit 1; }
# Refuse une sauvegarde si un autre serveur partage cette base.
RUNNING_CONTAINERS=$("$ENGINE" ps --format '{{.Names}}')

for other in $RUNNING_CONTAINERS; do
    [ "$other" = "$SERVICE" ] && continue
    mount=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' "$other")
    if [ "$mount" = "$SOURCE" ]; then
        echo "ERREUR: $other utilise aussi la base. Arreter les autres serveurs." >&2
        exit 1
    fi
done
# Valider le stockage avant toute interruption.
REPO=$(realpath "$SCRIPT_DIR/../..")
BACKUP_DIR=$(realpath -m "$BACKUP_DIR")

case "$BACKUP_DIR/" in
    "$REPO/"*)
        echo "ERREUR : sauvegarde dans le depot Git interdite." >&2
        exit 1
        ;;
esac

mkdir -p "$BACKUP_DIR"

if [ ! -O "$BACKUP_DIR" ] ||
   [ "$(stat -c %a "$BACKUP_DIR")" != 700 ]; then
    echo "ERREUR : repertoire prive 700 requis." >&2
    exit 1
fi

"$ENGINE" image inspect "$IMAGE" >/dev/null

WAS_RUNNING=$("$ENGINE" inspect -f '{{.State.Running}}' "$SERVICE")
PARTIAL=""
PENDING=""
cleanup() {
    status=$?
    trap - EXIT HUP INT TERM
    if [ "$WAS_RUNNING" = true ]; then
        if storage_helper_absent; then
            "$ENGINE" start "$SERVICE" >/dev/null || status=1
        else
            echo "ERREUR : redemarrage automatique suspendu." >&2
            status=1
        fi
    fi
    if [ "$status" -ne 0 ]; then
        echo "ERREUR: sauvegarde non validee. Fichier provisoire: $PARTIAL" >&2
    fi
    if [ -n "$PENDING" ]; then
        # Une publication n'est complete que si les deux liens existent.
        if ! { [ "$PARTIAL" -ef "$BACKUP_DIR/$FILE" ] &&
               [ "$PARTIAL.sha256" -ef "$BACKUP_DIR/$FILE.sha256" ]; }; then

            if [ "$PARTIAL" -ef "$BACKUP_DIR/$FILE" ]; then
                rm -f -- "$BACKUP_DIR/$FILE" || status=1
            fi

            if [ "$PARTIAL.sha256" -ef "$BACKUP_DIR/$FILE.sha256" ]; then
                rm -f -- "$BACKUP_DIR/$FILE.sha256" || status=1
            fi
        fi

        rm -rf -- "$PENDING" || status=1
    fi
    exit "$status"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
if [ "$WAS_RUNNING" = true ]; then
    echo 'Arret temporaire de SENAITE pour une sauvegarde coherente...'
    "$ENGINE" stop --time 60 "$SERVICE" >/dev/null
fi
FILE="senaite-data-$(date -u +%Y%m%d-%H%M%S)-$$.tar.gz"

PENDING=$(mktemp -d "$BACKUP_DIR/.pending.XXXXXXXX")
PARTIAL="$PENDING/$FILE"

echo "Stockage sauvegarde: $SOURCE"

"$ENGINE" run --rm --pull never \
    --name "$STORAGE_HELPER" --network none \
    --mount "type=bind,source=$SCRIPT_DIR/check-zodb-blobs.py,target=/opt/trimeta-check-zodb.py,readonly" \
    --volumes-from "$SERVICE:ro" \
    --entrypoint /bin/sh "$IMAGE" -eu -c '
        marker=/data/.trimeta-restore-in-progress

        if [ -e "$marker" ] || [ -L "$marker" ]; then
            echo "ERREUR : restauration incomplete. Sauvegarde interdite." >&2
            exit 1
        fi

        /home/senaite/senaitelims/bin/zopepy /opt/trimeta-check-zodb.py >&2
        exec /bin/tar czf - -C /data .
    ' > "$PARTIAL"

"$PYTHON" "$SCRIPT_DIR/validate-backup.py" "$PARTIAL"

(
    cd "$PENDING"
    sha256sum "$FILE" > "$FILE.sha256"
    sha256sum -c --strict "$FILE.sha256"
)

chmod 600 "$PARTIAL" "$PARTIAL.sha256"

# Publier sans ecraser une archive existante.
# L'empreinte est publiee en dernier.
ln -T -- "$PARTIAL" "$BACKUP_DIR/$FILE"
ln -T -- "$PARTIAL.sha256" "$BACKUP_DIR/$FILE.sha256"

sync -f "$BACKUP_DIR"

echo "Sauvegarde complete: $BACKUP_DIR/$FILE"

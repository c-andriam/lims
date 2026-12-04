#!/bin/sh
set -eu
umask 077

: "${ENGINE:?Moteur requis}"

SERVICE="${SERVICE:-senaite}"
RECOVER="${RECOVER:-no}"
FILE="${FILE:-}"

case "$SERVICE" in
    ''|.|..|*[!a-zA-Z0-9_.-]*) exit 1 ;;
esac

case "$RECOVER" in
    yes|no) ;;
    *) exit 1 ;;
esac
EMPTY_TARGET_VOLUME="${EMPTY_TARGET_VOLUME:-}"
CONFIRM="${CONFIRM:-}"
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

. "$SCRIPT_DIR/storage-helper.sh"

storage_helper_absent || exit 1

fail()
{
    echo "ERREUR : $1" >&2
    exit 1
}

[ "$CONFIRM" = yes ] ||
    fail "Confirmation CONFIRM=yes requise."

[ -n "$FILE" ] && [ -f "$FILE" ] && [ ! -L "$FILE" ] ||
    fail "Archive reguliere requise."

[ -f "$FILE.sha256" ] && [ ! -L "$FILE.sha256" ] ||
    fail "Empreinte SHA-256 obligatoire."

NAME=$(basename "$FILE")

case "$NAME" in
    *[!a-zA-Z0-9_.-]*|-*)
        fail "Nom d'archive non conforme."
        ;;
esac

case "$NAME" in
    *.tar.gz) ;;
    *) fail "Extension d'archive invalide." ;;
esac

ROOT="$HOME/.local/share/trimeta-lims"

STAGING=$(mktemp -d "$ROOT/.restore.XXXXXXXX")

trap 'rm -rf -- "$STAGING"' EXIT
trap 'exit 1' HUP INT TERM

# Travailler sur une copie privee et stable.
cp -- "$FILE" "$STAGING/$NAME"
cp -- "$FILE.sha256" "$STAGING/$NAME.sha256"

chmod 600 "$STAGING/$NAME" "$STAGING/$NAME.sha256"

(
    cd "$STAGING"

    sha256sum "$NAME" > calculated.sha256

    cmp -s calculated.sha256 "$NAME.sha256"
) || fail "Empreinte SHA-256 invalide."

"${PYTHON:-python3}" \
    "$SCRIPT_DIR/validate-backup.py" "$STAGING/$NAME"

echo "Archive et empreinte validees : OK"

SOURCE=$("$ENGINE" inspect -f \
    '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' \
    "$SERVICE")

[ -n "$SOURCE" ] ||
    fail "Aucun stockage /data."

IMAGE=$("$ENGINE" inspect -f '{{.Image}}' "$SERVICE")

"$ENGINE" image inspect "$IMAGE" >/dev/null

check_target()
{
    RUNNING=$("$ENGINE" inspect -f \
        '{{.State.Running}}' "$SERVICE")

    [ "$RUNNING" = false ] ||
        fail "Le conteneur cible doit etre arrete."

    CURRENT=$("$ENGINE" inspect -f \
        '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' \
        "$SERVICE")

    [ "$CURRENT" = "$SOURCE" ] ||
        fail "Le stockage cible a change."

    if [ -n "$EMPTY_TARGET_VOLUME" ]; then
        volume=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Type}}:{{.Name}}{{end}}{{end}}' "$SERVICE")
        [ "$volume" = "volume:$EMPTY_TARGET_VOLUME" ] || fail "Identite du volume neuf incorrecte."
    fi

    RUNNING_CONTAINERS=$("$ENGINE" ps --format '{{.Names}}')

    for OTHER in $RUNNING_CONTAINERS
    do
        MOUNT=$("$ENGINE" inspect -f \
            '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Source}}{{end}}{{end}}' \
            "$OTHER")

        [ "$MOUNT" != "$SOURCE" ] ||
            fail "Un autre conteneur utilise la base."
    done
}

check_target

# Le verrou est deja acquis par restore.sh.

if [ -n "$EMPTY_TARGET_VOLUME" ]; then
    [ "$RECOVER" = no ] || fail "Choisir initialisation ou recuperation."
    # Une extraction interrompue sera reprise avec cette meme archive.
    SAFETY_RECORD=$(cat "$STAGING/calculated.sha256")
elif [ "$RECOVER" = yes ]; then
    # Ne jamais sauvegarder une base partiellement restauree.
    SAFETY_RECORD=$(cat "$STAGING/calculated.sha256")

    echo "Mode de recuperation active."
else
    if BACKUP_OUTPUT=$(
        ENGINE="$ENGINE" SERVICE="$SERVICE" IMAGE="$IMAGE" \
        BACKUP_DIR="$ROOT/backups/before-restore/$SERVICE" \
        sh "$SCRIPT_DIR/backup-core.sh"
    ); then
        printf '%s\n' "$BACKUP_OUTPUT"
    else
        printf '%s\n' "$BACKUP_OUTPUT" >&2
        fail "Sauvegarde de secours impossible."
    fi

    SAFETY_FILE=$(printf '%s\n' "$BACKUP_OUTPUT" |
        sed -n 's/^Sauvegarde complete: //p')

    [ -f "$SAFETY_FILE" ] ||
        fail "Sauvegarde de secours introuvable."

    SAFETY_RECORD=$(
        cd "$(dirname "$SAFETY_FILE")"
        sha256sum -c --strict "$(basename "$SAFETY_FILE").sha256" >&2
        sha256sum "$(basename "$SAFETY_FILE")"
    )

    echo "Sauvegarde de secours : OK"
fi

check_target

echo "Restauration vers $SOURCE"

"$ENGINE" run --rm -i --pull never --network none \
    --name "$STORAGE_HELPER" \
    --mount "type=bind,source=$SCRIPT_DIR/check-zodb-blobs.py,target=/opt/trimeta-check-zodb.py,readonly" \
    --volumes-from "$SERVICE" \
    --entrypoint /bin/sh "$IMAGE" -eu -c '
        umask 077

        marker=/data/.trimeta-restore-in-progress
        mode="$1"
        record="$2"
        if [ -n "${3:-}" ]; then
            first=$(find /data -mindepth 1 -maxdepth 1 -print -quit)
            [ -z "$first" ] || { echo "ERREUR : volume cible non vide." >&2; exit 1; }
        fi

        if [ "$mode" = yes ]; then
            if [ ! -f "$marker" ] || [ -L "$marker" ]; then
                echo "ERREUR : marqueur de recuperation invalide." >&2
                exit 1
            fi

            if [ "$(cat "$marker")" != "$record" ]; then
                echo "ERREUR : sauvegarde de secours non conforme." >&2
                exit 1
            fi
        else
            if [ -e "$marker" ] || [ -L "$marker" ]; then
                echo "ERREUR : restauration precedente incomplete." >&2
                exit 1
            fi

            (
                set -C
                printf "%s\n" "$record" > "$marker"
            )
        fi

        sync -f /data

        if [ -z "${3:-}" ]; then
            find /data -mindepth 1 -maxdepth 1 \
                ! -name .trimeta-restore-in-progress \
                -exec rm -rf -- {} +
        fi

        tar xzf - -C /data
        /home/senaite/senaitelims/bin/zopepy /opt/trimeta-check-zodb.py

        sync -f /data

        rm -- "$marker"

        sync -f /data

    ' trimeta-restore "$RECOVER" "$SAFETY_RECORD" "$EMPTY_TARGET_VOLUME" \
    < "$STAGING/$NAME"

echo "Restauration terminee. Conteneur maintenu a l arret."

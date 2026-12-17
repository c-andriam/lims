#!/bin/sh
# CI only: backup the stopped synthetic site and restore to a distinct new volume.
set -eu
umask 077
test "${GITHUB_ACTIONS:-}" = true
test "${RUNNER_ENVIRONMENT:-}" = github-hosted
: "${RUNNER_TEMP:?}" "${GITHUB_SHA:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}"
case "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" in
    *[!0-9:]*) exit 1 ;;
esac
base=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
cd "$base/../../.."
dest="$HOME/lims-phase2-recette"
test "$(cat "$dest/source-revision")" = "$GITHUB_SHA"
source=senaite-phase2-recette
original=senaite_phase2_recette_data
image=docker.io/senaite/senaite@sha256:74be8f37736980d1615aed616a20562fa5326044173ea6675a28146450181ff3
test "$(docker inspect "$source" --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Type}}:{{.Name}}{{end}}{{end}}')" = "volume:$original"
test "$(docker inspect "$source" --format '{{.Image}}')" = "$(docker image inspect "$image" --format '{{.Id}}')"
test "$(docker network inspect lims-phase2-recette-net --format '{{.Internal}}')" = true
docker compose -f "$dest/compose.yml" stop -t 60 lims
test "$(docker inspect "$source" --format '{{.State.Running}} {{.State.ExitCode}}')" = 'false 0'
target="phase2-restore-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
volume="$target-data"
if docker container inspect "$target" >/dev/null 2>&1; then
    echo "Restore container already exists; refusing" >&2
    exit 1
fi
if docker volume inspect "$volume" >/dev/null 2>&1; then
    echo "Restore volume already exists; refusing" >&2
    exit 1
fi
private=$(mktemp -d "$RUNNER_TEMP/qa-recovery.XXXXXXXX")
container_created=no
volume_created=no
cleanup() {
    status=$?
    trap - EXIT
    if [ "$container_created" = yes ]; then docker rm -f "$target" >/dev/null || status=1; fi
    if [ "$volume_created" = yes ]; then docker volume rm "$volume" >/dev/null || status=1; fi
    rm -rf -- "$private" || status=1
    exit "$status"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -m 700 "$private/home" "$private/archive"
HOME="$private/home" ENGINE=docker SERVICE="$source" BACKUP_DIR="$private/archive" sh scripts/backup.sh
set -- "$private/archive"/*.tar.gz
test "$#" -eq 1
test -f "$1"
archive="$1"
(cd "$private/archive" && sha256sum -c --strict "$(basename "$archive").sha256")
expected=$(tar xOzf "$archive" ./filestorage/Data.fs | sha256sum | cut -d ' ' -f 1)
test -n "$expected"
docker volume create "$volume" >/dev/null
volume_created=yes
docker create --name "$target" --network none --mount "type=volume,source=$volume,target=/data,volume-nocopy" --entrypoint /bin/sh "$image" -c true >/dev/null
container_created=yes
HOME="$private/home" ENGINE=docker SERVICE="$target" EMPTY_TARGET_VOLUME="$volume" CONFIRM=yes FILE="$archive" sh scripts/restore.sh
actual=$(docker run --rm --pull never --network none --read-only --volumes-from "$target:ro" --entrypoint /bin/sh "$image" -c 'sha256sum /data/filestorage/Data.fs' | cut -d ' ' -f 1)
test "$actual" = "$expected"
echo "PASS restored Data.fs SHA-256"
docker run --rm --pull never --network none --read-only --tmpfs /tmp:size=192m,mode=1777 \
    --tmpfs /run/qualification:exec,size=192m,mode=0755 \
    --volumes-from "$target" -e QA_READBACK=recette -e QA_RESTORE=recette \
    -e HOME=/tmp -e TZ=Indian/Antananarivo -e PYTHONDONTWRITEBYTECODE=1 \
    --mount "type=bind,source=$dest/recipe,target=/recipe,readonly" \
    --mount "type=bind,source=$dest/bundle/addons/senaite.trimeta.samplefields,target=/addon,readonly" \
    --mount "type=bind,source=$dest/bundle/scripts/apply-profile.py,target=/apply-profile.py,readonly" \
    --mount "type=bind,source=$dest/packages,target=/packages,readonly" \
    --mount "type=bind,source=$dest/private/inituser,target=/qa-inituser,readonly" \
    --mount "type=bind,source=$base/check-ci-restored.py,target=/qa-readback.py,readonly" \
    --entrypoint /bin/sh "$image" /recipe/start.sh readback
test "$(docker inspect "$source" --format '{{.State.Running}}')" = false
echo "PASS consolidated restoration; original volume never restored over"

#!/bin/sh
set -eu
umask 077

SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

TEMP=$(mktemp -d)
trap 'rm -rf -- "$TEMP"' EXIT

mkdir -p "$TEMP/bin"
mkdir -p "$TEMP/data/filestorage"
mkdir -p "$TEMP/data/blobstorage"

python3 "$SOURCE/test-filestorage-fixture.py" "$TEMP/data/filestorage/Data.fs" synthetic

printf 'synthetic-blob' > \
    "$TEMP/data/blobstorage/test"

tar czf "$TEMP/valid.tar.gz" -C "$TEMP/data" .

export FIXTURE="$TEMP/valid.tar.gz"
export EVENTS="$TEMP/events"

cat > "$TEMP/bin/mock-docker" <<'MOCK'
#!/bin/sh
set -eu

case "$1" in
    inspect)
        case "$*" in
            *State.Running*) echo true ;;
            *Mounts*) echo /mock/data ;;
            *Image*) echo mock-image ;;
            *) exit 99 ;;
        esac
        ;;
    image)
        exit 0
        ;;
    ps)
        echo senaite-mock
        ;;
    stop)
        echo stop >> "$EVENTS"
        ;;
    start)
        echo start >> "$EVENTS"
        ;;
    run)
        echo archive >> "$EVENTS"

        case "$MODE" in
            interrupted)
                printf 'partial archive'
                exit 42
                ;;
            corrupted)
                printf 'invalid gzip archive'
                ;;
            *)
                cat "$FIXTURE"
                ;;
        esac
        ;;
    *)
        exit 99
        ;;
esac
MOCK

cat > "$TEMP/bin/ln" <<'MOCK'
#!/bin/sh
set -eu

case "$MODE:$*" in
    publication-failure:*.sha256*)
        exit 43
        ;;
esac

exec /usr/bin/ln "$@"
MOCK

chmod 755 "$TEMP/bin/mock-docker" "$TEMP/bin/ln"

export PATH="$TEMP/bin:$PATH"

run_test()
{
    export MODE="$1"
    export HOME="$TEMP/home-$MODE"
    export ENGINE="$TEMP/bin/mock-docker"
    export SERVICE=senaite-mock
    export IMAGE=mock-image

    DEST="$HOME/.local/share/trimeta-lims/backups/isolated/$SERVICE"

    mkdir -p "$HOME"

    : > "$EVENTS"

    STATUS=0

    sh "$SOURCE/backup.sh" > "$TEMP/output" 2>&1 ||
        STATUS=$?

    grep -qx stop "$EVENTS"
    grep -qx start "$EVENTS"

    test -z "$(find "$DEST" -name '.pending.*' -print)"

    if [ "$MODE" = success ]; then
        test "$STATUS" -eq 0

        (
            cd "$DEST"
            sha256sum -c --strict ./*.sha256
        )

        test "$(find "$DEST" -type f | wc -l)" -eq 2
    else
        test "$STATUS" -ne 0
        test "$(find "$DEST" -type f | wc -l)" -eq 0
    fi

    echo "$MODE : OK"
}

run_test success
run_test interrupted
run_test corrupted
run_test publication-failure

echo "MP02-H01 - 4/4 tests de robustesse : OK"

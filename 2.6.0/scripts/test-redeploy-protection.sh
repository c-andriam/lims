#!/bin/sh
set -eu

SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TEMP=$(mktemp -d)
trap 'rm -rf -- "$TEMP"' EXIT

mkdir -p "$TEMP/scripts" "$TEMP/.private"

cp "$SOURCE/redeploy.sh" "$TEMP/scripts/"

touch "$TEMP/.private/bootstrap-password"

cat > "$TEMP/scripts/prepare-bootstrap.py" <<'PY'
print("Preparation simulee : OK")
PY

cat > "$TEMP/scripts/fix-perms.sh" <<'MOCK'
#!/bin/sh
echo fix-perms >> "$EVENTS"
MOCK

cat > "$TEMP/mock-docker" <<'MOCK'
#!/bin/sh
set -eu

case "$1" in
    inspect)
        case "$3" in
            *Entrypoint*)
                echo '["/bin/sh","/opt/trimeta-scripts/secure-entrypoint.sh"]'
                ;;
            *Mounts*)
                echo "$PWD/.private/bootstrap-password|false"
                ;;
            *) exit 99 ;;
        esac
        ;;
    exec)
        case "$*" in
            *protect-bootstrap-files.sh*)
                if grep -q '^protect$' "$EVENTS"; then
                    echo protect >> "$EVENTS"
                    [ "$MODE" != post-failure ]
                else
                    echo protect >> "$EVENTS"
                    [ "$MODE" != pre-failure ]
                fi
                ;;
            *buildout*)
                echo buildout >> "$EVENTS"
                if [ "$MODE" = buildout-failure ]; then
                    exit 42
                fi
                ;;
            *) exit 99 ;;
        esac
        ;;
    *) exit 99 ;;
esac
MOCK

chmod 755 "$TEMP/mock-docker"

cd "$TEMP"

export EVENTS="$TEMP/events"
export ENGINE="$TEMP/mock-docker"
export SERVICE=senaite-simulated

run_test()
{
    export MODE="$1"

    EXPECTED_STATUS="$2"
    EXPECTED_EVENTS="$3"

    : > "$EVENTS"

    STATUS=0

    sh scripts/redeploy.sh > "$TEMP/output" 2>&1 ||
        STATUS=$?

    test "$STATUS" = "$EXPECTED_STATUS"

    test "$(cat "$EVENTS")" = "$EXPECTED_EVENTS"

    echo "$MODE : OK"
}

FULL_EVENTS=$(printf '%s\n' \
    protect buildout protect fix-perms)

run_test success 0 "$FULL_EVENTS"
run_test buildout-failure 42 "$FULL_EVENTS"
run_test post-failure 1 "$FULL_EVENTS"
run_test pre-failure 1 protect

echo "H03.12 - 4/4 tests de robustesse : OK"

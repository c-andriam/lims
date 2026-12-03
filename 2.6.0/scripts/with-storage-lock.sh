#!/bin/sh
set -eu
umask 077

ROOT="$HOME/.local/share/trimeta-lims"
LOCK="$ROOT/operations.lock"

mkdir -p "$ROOT"

test ! -L "$ROOT"
test -O "$ROOT"
test "$(stat -c %a "$ROOT")" = 700
test ! -L "$LOCK"

: >> "$LOCK"

test -f "$LOCK"
test -O "$LOCK"
test "$(stat -c %a "$LOCK")" = 600

STATUS=0

flock -n -E 75 "$LOCK" "$@" || STATUS=$?

if [ "$STATUS" -eq 75 ]; then
    echo "ERREUR : operation de stockage deja en cours." >&2
fi

exit "$STATUS"

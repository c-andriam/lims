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

# util-linux flock transmet le descripteur verrouille a ses descendants.
# Pour une operation imbriquee, reprendre le verrou sur la meme description
# de fichier ouverte. Une autre description du meme inode reste en conflit.
for inherited in /proc/self/fd/*; do
    if [ "$inherited" -ef "$LOCK" ]; then
        if flock -n -E 75 "${inherited##*/}"; then
            if [ "${1:-}" = --assert-held ]; then exit 0; fi
            exec "$@"
        fi
    fi
done

if [ "${1:-}" = --assert-held ]; then
    echo "ERREUR : utiliser la cible publique sous verrou de stockage." >&2
    exit 1
fi
STATUS=0

case "${2:-}" in
    _locked-auto|_locked-repair-https)
        flock -w 5 -E 75 "$LOCK" "$@" || STATUS=$? ;;
    *) flock -n -E 75 "$LOCK" "$@" || STATUS=$? ;;
esac

if [ "$STATUS" -eq 75 ]; then
    echo "ERREUR : operation de stockage deja en cours." >&2
    report=$(dirname "$0")/lock-status.py
    if [ -f "$report" ]; then python3 "$report" >&2 || :; fi
fi

exit "$STATUS"

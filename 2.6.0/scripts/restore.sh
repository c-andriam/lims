#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

exec sh "$SCRIPT_DIR/with-storage-lock.sh" \
    sh "$SCRIPT_DIR/restore-core.sh"

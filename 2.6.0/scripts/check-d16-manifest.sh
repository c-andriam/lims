#!/bin/sh
# Verify every qualification source, including newly added scripts.
set -eu
cd "$(dirname "$0")/qualification/d16"
export LC_ALL=C
set -- *.py
test -f "$1"
sha256sum --strict --quiet -c SHA256SUMS
sha256sum -- "$@" | diff -u SHA256SUMS -
printf 'D16: %s qualification sources verified\n' "$#"

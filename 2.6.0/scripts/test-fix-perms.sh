#!/bin/sh
# Reproduire le mode prive laisse par Buildout, y compris apres un chown.
set -eu
script="$(pwd)/scripts/fix-perms.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
umask 077
name=senaite.trimeta.samplefields
root=addons/$name
meta=$root/$name.egg-info
mkdir -p "$root"
touch "$root/private"
repair() {
    TARGET="$1" QUIET=1 sh "$script"
}
repair addons
test ! -e "$meta"
mkdir -p "$meta/sub"
echo Trimeta > "$meta/PKG-INFO"
touch "$meta/sub/entry_points.txt"
for target in "$root" addons; do
    chmod 0700 "$meta" "$meta/sub"
    chmod 0600 "$meta/PKG-INFO" "$meta/sub/entry_points.txt"
    repair "$target"
    repair "$target"
    test "$(stat -c %a "$meta")" = 755
    test "$(stat -c %a "$meta/sub")" = 755
    test "$(stat -c %a "$meta/PKG-INFO")" = 644
    test "$(stat -c %a "$meta/sub/entry_points.txt")" = 644
    test "$(cat "$meta/PKG-INFO")" = Trimeta
    test "$(stat -c %a "$root/private")" = 600
done
ln -s ../private "$meta/link"
if repair addons 2>/dev/null; then exit 1; fi
rm "$meta/link"
ln "$root/private" "$meta/hardlink"
if repair addons 2>/dev/null; then exit 1; fi
test "$(stat -c %a "$root/private")" = 600
echo 'OK permissions des metadonnees Trimeta'

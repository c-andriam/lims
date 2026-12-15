#!/bin/sh
# Simulate capacity and service state without a Docker daemon or any backup.
set -eu
umask 077
src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/home" PATH="$tmp/bin:$PATH" TRIMETA_HTTPS_HOST=example.invalid
mkdir -p "$tmp/bin" "$tmp/scripts" "$HOME/.local/share/trimeta-lims/backups"
cp "$src/scheduled-backup.sh" "$src/with-storage-lock.sh" "$tmp/scripts/"
cd "$tmp"
cat > bin/docker <<'MOCK'
#!/bin/sh
test "$1" = inspect || exit 1
echo "$RUNNING"
MOCK
cat > bin/df <<'MOCK'
#!/bin/sh
test "$FREE" != error || exit 1
printf 'Avail\n %s\n' "$FREE"
MOCK
chmod 700 bin/docker bin/df
echo 'exit 0' > scripts/existing-senaite.sh
for action in backup wait-https; do
    cat > "scripts/$action.sh" <<'MOCK'
set -eu
sh scripts/with-storage-lock.sh --assert-held
basename "$0" >> "$HOME/calls"
MOCK
done

run_case() {
    export FREE="$1" RUNNING="$2"
    : > "$HOME/calls"
    result=fail
    if sh scripts/scheduled-backup.sh > "$HOME/output" 2>&1; then
        result=ok
    fi
    test "$result" = "$3"
    if [ "$result" = ok ]; then
        printf 'backup.sh\nwait-https.sh\n' | cmp - "$HOME/calls"
    else
        test ! -s "$HOME/calls"
        grep -Fq "$4" "$HOME/output"
    fi
    echo "OK free=$FREE running=$RUNNING status=$result"
}

run_case 4294967295 true fail 'espace disque insuffisant'
run_case 4294967296 true ok
run_case 4294967297 true ok
run_case 4294967297 false fail 'instance arretee'
run_case error true fail 'mesure espace disque impossible'
run_case unknown true fail 'capacite disque invalide'

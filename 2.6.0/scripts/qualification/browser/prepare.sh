#!/bin/sh
# Prepare a new browser test site only. Never reuse a working directory or volume.
set -eu
umask 077
base=$(CDPATH='' cd -- "$(dirname "$0")" && pwd)
cd "$base/../../.."
test -f scripts/apply-profile.py
test "$#" -eq 1
test -d "$1/senaite.storage-2.6.0/src"
test -d "$1/senaite.databox-1.5.0/src"
test -d "$1/qrcode-6.1/qrcode"
packages=$(realpath "$1")
dest=$HOME/lims-phase2-recette
test ! -e "$dest"
test "$(df -Pk "$HOME" | awk 'END {print $4}')" -gt 3145728
test "$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)" -gt 2097152
docker info >/dev/null
for name in senaite-phase2-recette senaite_phase2_recette_data lims-phase2-recette-net; do
    if docker inspect "$name" >/dev/null 2>&1; then echo "Already exists: $name" >&2; exit 1; fi
done
mkdir "$dest"
mkdir "$dest/bundle" "$dest/private" "$dest/recipe"
git archive HEAD addons/senaite.trimeta.samplefields scripts/apply-profile.py > "$dest/source.tar"
tar xf "$dest/source.tar" -C "$dest/bundle"
git rev-parse HEAD > "$dest/source-revision"
mkdir "$dest/packages"
cp -r "$packages/senaite.storage-2.6.0" "$packages/senaite.databox-1.5.0" "$packages/qrcode-6.1" "$dest/packages/"
python3 -B scripts/compile-mo.py "$dest/packages/senaite.storage-2.6.0/src/senaite/storage/locales"
cp "$base"/compose.yml "$dest/"
cp "$base"/start.sh "$base"/seed.py "$dest/recipe/"
chmod -R a+rX "$dest/bundle" "$dest/recipe" "$dest/packages"
cd "$dest"
python3 - <<'PY'
import base64,hashlib,secrets
s=secrets.token_urlsafe(27)
with open("private/access","x") as output:
    output.write(s+"\n")
with open("private/inituser","x") as output:
    output.write("admin:{SHA}"+base64.b64encode(hashlib.sha1(s.encode()).digest()).decode()+"\n")
with open("recipe/seed-access","x") as output:
    for i in range(5):
        output.write(secrets.token_urlsafe(26)+"\n")
PY
docker compose create --pull never
test "$(docker network inspect lims-phase2-recette-net --format '{{.Internal}} {{len .Containers}}')" = 'true 0'
test "$(docker ps -aq --filter volume=senaite_phase2_recette_data | wc -l)" = 1
test "$(docker inspect senaite-phase2-recette --format '{{.HostConfig.RestartPolicy.Name}} {{range .Mounts}}{{if .RW}}{{.Name}}:{{.Destination}}{{end}}{{end}}')" = 'no senaite_phase2_recette_data:/data'
docker compose start lims

# Surface startup failures before the browser begins, without printing secrets.
if [ "${GITHUB_ACTIONS:-}" = true ]; then
    for attempt in $(seq 1 90); do
        if docker logs senaite-phase2-recette 2>&1 | grep -q '^RECETTE_READY$'; then
            echo "PASS profiles installed twice and fixture provisioned"
            exit 0
        fi
        if [ "$(docker inspect senaite-phase2-recette --format '{{.State.Running}}')" != true ]; then
            docker logs senaite-phase2-recette 2>&1 | grep -E '^(  File |[a-zA-Z_.]+(Error|Exception|Conflict):|Profil actif:|Traceback|    File |    Line |    in file |    in: |    at: )' | tail -35 >&2
            exit 1
        fi
        sleep 5
    done
    echo "Synthetic fixture startup timeout" >&2
    exit 1
fi

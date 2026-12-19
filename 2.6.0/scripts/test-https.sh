#!/bin/sh
# Exercise TLS over a bridge without any laboratory or SENAITE volumes.
set -eu
dir=$(mktemp -d)
net=trimeta-tls-${dir##*.}
proxy=$net-proxy
backend=$net-backend
cleanup() {
    docker rm -fv "$proxy" "$backend" >/dev/null 2>&1 || :
    docker network rm "$net" >/dev/null 2>&1 || :
    rm -rf "$dir"
}
docker network create "$net" >/dev/null
trap cleanup EXIT
image=docker.io/library/caddy:2.10-alpine
printf ':8080 {\n respond "SENAITE test" 200\n}\n' > "$dir/backend"
docker run -d --name "$backend" --network "$net" --network-alias senaite \
    -v "$dir/backend:/etc/caddy/Caddyfile:ro" "$image"
docker run -d --name "$proxy" --network "$net" -p 127.0.0.1:18443:18443 \
    -e LIMS_HTTPS_HOST=127.0.0.1 -e LIMS_HTTPS_PORT=18443 \
    -v "$PWD/Caddyfile:/etc/caddy/Caddyfile:ro" "$image"
ENGINE=docker PROXY="$proxy" HTTPS_HOST=127.0.0.1 HTTPS_PORT=18443 READY_TIMEOUT=30 \
    sh scripts/wait-https.sh || { docker logs "$proxy"; exit 1; }
docker exec "$proxy" cat /data/caddy/pki/authorities/local/root.crt > "$dir/root.crt"
openssl s_client -connect 127.0.0.1:18443 -noservername -verify_ip 127.0.0.1 \
    -verify_return_error -CAfile "$dir/root.crt" </dev/null > "$dir/handshake"
grep -F 'Verify return code: 0 (ok)' "$dir/handshake"
curl -qfsS --noproxy '*' --cacert "$dir/root.crt" https://127.0.0.1:18443/senaite/login_form | grep -F 'SENAITE test'
docker run --rm -v "$PWD/Caddyfile.existing:/etc/caddy/Caddyfile:ro" \
    -e LIMS_HTTPS_HOST=127.0.0.1 -e LIMS_HTTPS_PORT=18443 "$image" \
    caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile

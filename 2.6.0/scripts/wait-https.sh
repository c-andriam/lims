#!/bin/sh
# Attend une vraie page SENAITE via HTTPS et verifie le certificat du proxy.
set -eu
: "${ENGINE:?Moteur requis}"
: "${HTTPS_HOST:?Hote HTTPS requis}"
: "${HTTPS_PORT:?Port HTTPS requis}"
PROXY=${PROXY:-senaite-https}
TIMEOUT=${READY_TIMEOUT:-600}
case "$TIMEOUT" in ''|*[!0-9]*) echo 'READY_TIMEOUT doit etre un entier positif.' >&2; exit 1;; esac
[ "$TIMEOUT" -gt 0 ] || exit 1
URL="https://$HTTPS_HOST:$HTTPS_PORT/senaite"
CA=$(mktemp)
trap 'rm -f "$CA"' EXIT
trap 'exit 1' HUP INT TERM
START=$(date +%s)
while :; do
    if "$ENGINE" exec "$PROXY" cat /data/caddy/pki/authorities/local/root.crt > "$CA" 2>/dev/null && [ -s "$CA" ]; then
        if RESULT=$(curl --noproxy '*' --cacert "$CA" --proto '=https' --proto-redir '=https' --max-time 5 --max-redirs 5 -Ls -o /dev/null -w '%{http_code} %{url_effective}' "$URL/login_form"); then
            case "$RESULT" in
                "200 $URL/"*) printf 'SENAITE disponible -> %s/\n' "$URL"; exit 0 ;;
            esac
        fi
    fi
    if [ $(($(date +%s) - START)) -ge "$TIMEOUT" ]; then
        echo "ERREUR: SENAITE indisponible sur $URL apres ${TIMEOUT}s." >&2
        echo "Verifier le port, le pare-feu et les logs des deux conteneurs (make ps)." >&2
        "$ENGINE" logs --tail 30 "$PROXY" >&2 || true
        "$ENGINE" logs --tail 30 senaite >&2 || true
        exit 1
    fi
    sleep 2
done

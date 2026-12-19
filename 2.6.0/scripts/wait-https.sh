#!/bin/sh
# Verify the proxy CA and the final login URL, never bypass TLS verification.
set -eu
: "${ENGINE:?Moteur requis}"
: "${HTTPS_HOST:?Hote HTTPS requis}"
: "${HTTPS_PORT:?Port HTTPS requis}"
PROXY=${PROXY:-senaite-https}
TIMEOUT=${READY_TIMEOUT:-45}
case "$TIMEOUT" in ''|*[!0-9]*) echo 'Délai HTTPS invalide.' >&2; exit 1;; esac
[ "$TIMEOUT" -gt 0 ] || exit 1
URL="https://$HTTPS_HOST:$HTTPS_PORT/senaite"
CA=$(mktemp)
trap 'rm -f "$CA"' EXIT
trap 'exit 130' INT
trap 'exit 1' HUP TERM
start=$(date +%s)
deadline=$((start + TIMEOUT))
next=$start
tls_errors=0
echo "Vérification de $URL/login_form (délai ${TIMEOUT}s)"
while :; do
    remaining=$((deadline - $(date +%s)))
    [ "$remaining" -gt 0 ] || break
    limit=$remaining
    [ "$limit" -le 5 ] || limit=5
    reason="certificat racine de Caddy indisponible"
    if timeout -k 1 "$limit" "$ENGINE" exec "$PROXY" cat /data/caddy/pki/authorities/local/root.crt > "$CA" 2>/dev/null && [ -s "$CA" ]; then
        limit=$((deadline - $(date +%s)))
        [ "$limit" -gt 0 ] || break
        [ "$limit" -le 5 ] || limit=5
        if result=$(curl -q --noproxy '*' --cacert "$CA" --proto '=https' --proto-redir '=https' --max-time "$limit" --max-redirs 5 -Ls -o /dev/null -w '%{http_code} %{url_effective}' "$URL/login_form"); then
            case "$result" in
                "200 $URL/"*) echo "SENAITE disponible -> $URL/"; exit 0 ;;
            esac
            reason="HTTP ${result%% *} ou redirection hors site"
            tls_errors=0
        else
            rc=$?
            case "$rc" in
                35|60) reason="échec TLS (curl $rc), vérifier le nom et le certificat Caddy"
                       tls_errors=$((tls_errors + 1)) ;;
                *) reason="connexion HTTPS impossible (curl $rc)"; tls_errors=0 ;;
            esac
        fi
    else
        tls_errors=0
    fi
    now=$(date +%s)
    if [ "$now" -ge "$next" ]; then
        echo "HTTPS après $((now-start))s : $reason" >&2
        next=$((now + 10))
    fi
    [ "$tls_errors" -lt 3 ] && [ "$now" -lt "$deadline" ] || break
    sleep 1
done
echo "Échec HTTPS : ${reason:-délai dépassé}. Diagnostic : $ENGINE logs --tail 30 $PROXY" >&2
exit 1

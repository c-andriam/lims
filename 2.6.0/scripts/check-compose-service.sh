#!/bin/sh
set -eu

ENGINE="${ENGINE:-docker}"

PROJECT="${1:?Projet Compose requis}"
SERVICE="${2:?Service Compose requis}"
EXPECTED="${3:?Nom du conteneur attendu requis}"

NAMES=$("$ENGINE" ps -a \
    --filter "label=com.docker.compose.project=$PROJECT" \
    --filter "label=com.docker.compose.service=$SERVICE" \
    --format '{{.Names}}')

case "$NAMES" in
    ""|"$EXPECTED")
        echo "Identite Compose : conforme."
        ;;
    *)
        echo "ERREUR : collision de conteneurs Compose." >&2
        printf '%s\n' "$NAMES" >&2
        echo "Aucune recreation autorisee." >&2
        exit 1
        ;;
esac

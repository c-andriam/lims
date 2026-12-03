#!/bin/sh

STORAGE_HELPER="trimeta-storage-$SERVICE"

storage_helper_absent()
{
    if ! CONTAINERS=$(
        "$ENGINE" ps -a --format '{{.Names}}'
    ); then
        echo "ERREUR : inventaire Docker impossible." >&2
        return 1
    fi

    if printf '%s\n' "$CONTAINERS" |
        grep -Fxq "$STORAGE_HELPER"
    then
        echo "ERREUR : conteneur auxiliaire encore present." >&2
        return 1
    fi

    return 0
}

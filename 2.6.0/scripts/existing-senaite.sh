#!/bin/sh
# Le serveur historique a son propre projet et son propre volume.
# Ne jamais le remplacer par un conteneur du depot.
set -eu
: "${ENGINE:?Moteur requis}"
[ "$ENGINE" = docker ] || exit 1
project=$("$ENGINE" inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' senaite 2>/dev/null) || exit 1
case "$project" in senaite|lims-trimeta) ;; *) exit 1 ;; esac
case "${1:-}" in
    detect) exit 0 ;;
    start)
        volume=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' senaite)
        if [ "$volume" != senaite_senaite_data ]; then
            echo "ERREUR: volume historique inattendu ($volume); aucun demarrage." >&2
            exit 1
        fi
        if [ "$project" = senaite ]; then
            echo "ERREUR: instance historique sans le code Trimeta du depot." >&2
            echo "Pour installer les ameliorations: make deploy CONFIRM=yes (maintenance)." >&2
            exit 1
        fi
        addon=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/home/senaite/senaitelims/src/senaite.trimeta.samplefields"}}{{.Source}}{{end}}{{end}}' senaite)
        if [ "$addon" != "$(pwd)/addons/senaite.trimeta.samplefields" ]; then
            echo "ERREUR: montage Trimeta absent ou different du depot courant ($addon)." >&2
            exit 1
        fi
        state=$("$ENGINE" inspect -f '{{.State.Status}}' senaite)
        case "$state" in
            running) echo "SENAITE historique deja actif; volume $volume conserve." ;;
            exited|created) "$ENGINE" start senaite ;;
            *) echo "ERREUR: etat SENAITE inattendu ($state)." >&2; exit 1 ;;
        esac
        if ! "$ENGINE" port senaite 8080/tcp | grep -Eq '^(0\.0\.0\.0|127\.0\.0\.1):8080$'; then
            echo "ERREUR: SENAITE historique doit publier HTTP sur 127.0.0.1:8080 ou 0.0.0.0:8080." >&2
            exit 1
        fi
        ;;
    *) exit 2 ;;
esac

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
    start|check)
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
        entrypoint=$("$ENGINE" inspect -f '{{json .Config.Entrypoint}}' senaite)

        if [ "$entrypoint" != '["/bin/sh","/opt/trimeta-scripts/secure-entrypoint.sh"]' ]; then
            echo "ERREUR: ancien mecanisme de demarrage detecte." >&2
            echo "Migration securisee du conteneur requise." >&2
            exit 1
        fi

        private_mount=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/opt/trimeta-private/bootstrap-password"}}{{.Source}}|{{.RW}}{{end}}{{end}}' senaite)

        if [ "$private_mount" != "$(pwd)/.private/bootstrap-password|false" ]; then
            echo "ERREUR: montage prive absent ou non conforme." >&2
            exit 1
        fi

        config_mount=$("$ENGINE" inspect -f '{{range .Mounts}}{{if eq .Destination "/opt/trimeta-config/trimeta.cfg"}}{{.Source}}|{{.RW}}{{end}}{{end}}' senaite)

        if [ "$config_mount" != "$(pwd)/trimeta.cfg|false" ]; then
            echo "ERREUR: configuration generale non conforme." >&2
            exit 1
        fi

        test -f .private/bootstrap-password || {
            echo "ERREUR: secret local absent." >&2
            exit 1
        }

        python3 scripts/prepare-bootstrap.py

        binding=$("$ENGINE" inspect -f '{{range (index .HostConfig.PortBindings "8080/tcp")}}{{.HostIp}}:{{.HostPort}};{{end}}' senaite)
        if [ "$binding" != "127.0.0.1:8080;" ]; then
            echo "ERREUR: liaison HTTP locale 127.0.0.1:8080 requise." >&2
            exit 1
        fi

        if [ "${1:-}" = check ]; then
            echo "Configuration du conteneur : conforme."
            exit 0
        fi

        state=$("$ENGINE" inspect -f '{{.State.Status}}' senaite)
        case "$state" in
            running) echo "SENAITE historique deja actif; volume $volume conserve." ;;
            exited|created) "$ENGINE" start senaite ;;
            *) echo "ERREUR: etat SENAITE inattendu ($state)." >&2; exit 1 ;;
        esac
        ;;
    *) exit 2 ;;
esac

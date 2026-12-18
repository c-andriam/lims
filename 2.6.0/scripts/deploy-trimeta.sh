#!/bin/sh
# Migration explicite du code, sans restauration ni remplacement de la base.
# Le conteneur d'origine est conserve, arrete et sans redemarrage automatique.
set -eu
if [ "${CONFIRM:-}" != yes ]; then
    echo "Maintenance avec interruption et activation du profil Trimeta." >&2
    echo "Lancer make deploy CONFIRM=yes apres accord du laboratoire." >&2
    exit 1
fi
legacy=senaite
saved=senaite-legacy
volume=senaite_senaite_data
project=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$legacy")
[ "$project" = senaite ] || { echo "ERREUR: projet historique attendu; verifier avant de continuer." >&2; exit 1; }
actual=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$legacy")
[ "$actual" = "$volume" ] || { echo "ERREUR: volume inattendu ($actual)." >&2; exit 1; }
if docker container inspect "$saved" >/dev/null 2>&1; then
    echo "ERREUR: $saved existe deja; verifier la migration precedente." >&2
    exit 1
fi
ENGINE=docker sh scripts/check-compose-service.sh \
    lims-trimeta senaite senaite
docker volume inspect "$volume" >/dev/null
python3 scripts/prepare-bootstrap.py
docker compose -p lims-trimeta -f compose.yml -f compose.production.yml config --quiet
# Avant l'interruption: verifier code et traductions.
make test-pure
make i18n
# Ne pas changer l'image ni le port historique pendant cette migration.
docker image inspect docker.io/senaite/senaite:v2.6.0 >/dev/null
was_running=$(docker inspect -f '{{.State.Running}}' "$legacy")
if [ "$was_running" = true ]; then docker stop --time 60 "$legacy"; fi
# La sauvegarde existante verifie le contenu et calcule le SHA-256.
# Elle ne relance pas un conteneur qui etait deja arrete.
if ! ENGINE=docker SERVICE="$legacy" sh scripts/backup.sh; then
    if [ "$was_running" = true ]; then
        names=$(docker ps -a --format '{{.Names}}')
        writers=$(docker ps --filter "volume=$volume" --format '{{.Names}}')
        if [ -z "$writers" ] && ! printf '%s\n' "$names" | grep -Fxq trimeta-storage-senaite; then
            docker start "$legacy"
        fi
    fi
    exit 1
fi
writers=$(docker ps --filter "volume=$volume" --format '{{.Names}}')
[ -z "$writers" ] || { echo "Volume encore utilise." >&2; exit 1; }
docker update --restart=no "$legacy"
docker rename "$legacy" "$saved"
# Apres ce point, ne jamais relancer automatiquement l'ancien code
# sur une base dont le profil peut avoir ete modifie.
trap 'echo "Migration interrompue. Ancien conteneur conserve: senaite-legacy. Voir backups/ et les logs; ne pas relancer les deux instances." >&2' EXIT
docker compose -p lims-trimeta -f compose.yml -f compose.production.yml up --no-start
actual=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' senaite)
[ "$actual" = "$volume" ] || { echo "ERREUR: volume de destination inattendu." >&2; exit 1; }
# Un seul processus ouvre la ZODB. Le script valide la version et les catalogues
# avant de valider sa transaction. Il refuse de creer un site neuf ici.
docker compose -p lims-trimeta -f compose.yml -f compose.production.yml run --rm --no-deps senaite run /opt/trimeta-scripts/apply-profile.py
docker compose -p lims-trimeta -f compose.yml -f compose.production.yml up -d
trap - EXIT
echo "Profil Trimeta applique. Ancien conteneur conserve a l'arret: $saved."

#!/bin/sh
set -eu
umask 077

BASE=$(pwd)
TEMP=$(mktemp -d)

trap 'rm -rf "$TEMP"' EXIT

mkdir -p "$TEMP/bin" "$TEMP/scripts"

cp "$BASE/scripts/existing-senaite.sh" "$TEMP/scripts/"
cp "$BASE/scripts/prepare-bootstrap.py" "$TEMP/scripts/"

cd "$TEMP"

python3 scripts/prepare-bootstrap.py >/dev/null

cat > bin/docker <<'MOCK'
#!/bin/sh
set -eu

case "$1" in
    inspect)
        case "$3" in
            *Config.Labels*)
                echo "lims-trimeta"
                ;;
            *Config.Entrypoint*)
                if [ "${MODE:-}" = old ]; then
                    echo '["/docker-entrypoint.sh"]'
                else
                    echo '["/bin/sh","/opt/trimeta-scripts/secure-entrypoint.sh"]'
                fi
                ;;
            *bootstrap-password*)
                if [ "${MODE:-}" = mount ]; then
                    echo "$(pwd)/incorrect|true"
                else
                    echo "$(pwd)/.private/bootstrap-password|false"
                fi
                ;;
            *trimeta.cfg*)
                echo "$(pwd)/trimeta.cfg|false"
                ;;
            *samplefields*)
                echo "$(pwd)/addons/senaite.trimeta.samplefields"
                ;;
            *"/data"*)
                echo "senaite_senaite_data"
                ;;
            *HostConfig.PortBindings*)
                if [ "$MODE" = exposed ]; then echo "0.0.0.0:8080;"; else echo "127.0.0.1:8080;"; fi
                ;;
            *State.Status*)
                echo "exited"
                ;;
            *)
                exit 1
                ;;
        esac
        ;;
    start|stop|restart|rm)
        touch operation-interdite
        ;;
    port)
        echo "127.0.0.1:8080"
        ;;
    *)
        exit 1
        ;;
esac
MOCK

chmod 700 bin/docker

export PATH="$TEMP/bin:$PATH"
export ENGINE=docker

reject()
{
    if sh scripts/existing-senaite.sh "$2" \
        >/dev/null 2>&1
    then
        echo "ECHEC : $1"
        exit 1
    fi

    test ! -e operation-interdite

    echo "$1 : OK"
}

export MODE=old
reject "I01 - Refus ancien entrypoint" start

export MODE=mount
reject "I02 - Refus montage prive incorrect" start

export MODE=valid
rm .private/bootstrap-password
reject "I03 - Refus secret absent" start

python3 scripts/prepare-bootstrap.py >/dev/null

chmod 644 .private/bootstrap-password
reject "I04 - Refus secret non protege" start

chmod 600 .private/bootstrap-password

sh scripts/existing-senaite.sh check >/dev/null
test ! -e operation-interdite

echo "I05 - Configuration conforme sans demarrage : OK"
export MODE=exposed
reject "I06 - Refus HTTP public" start

echo "Tests des protections : 6/6 OK"

#!/bin/sh
set -eu
umask 077
cd /home/senaite/senaitelims
r=/run/qualification
if [ "${1:-}" = "readback" ]; then
    test "${QA_READBACK:-}" = "recette"
    test -f /data/.recette
    test -f /data/.ready
    test -f /data/.seeded
    test -r /qa-readback.py
fi
if [ ! -f /data/.recette ]; then
    test -z "$(find /data -mindepth 1 ! -type d -print -quit)"
    touch /data/.recette
fi
mkdir -p /data/filestorage /data/blobstorage /data/cache /data/instance /data/log
cp -r parts/instance "$r/instance"
cp bin/instance "$r/control"
cp -r /addon "$r/addon"
cp /qa-inituser "$r/instance/inituser"
for f in "$r/control" "$r/instance/bin/"* "$r/instance/etc/zope.conf" "$r/instance/etc/wsgi.ini"; do
    sed -i "s|/home/senaite/senaitelims/parts/instance|$r/instance|g" "$f"
done
sed -i 's|/home/senaite/senaitelims/var/.python-eggs|/tmp/python-eggs|' "$r/instance/etc/zope.conf"
# Mirror the explicit Buildout zcml entries on the isolated Python path.
mkdir -p "$r/instance/etc/package-includes"
for package in senaite.databox senaite.storage; do
    printf '<include package="%s" />\n' "$package" > "$r/instance/etc/package-includes/999-$package-configure.zcml"
done
chown -R senaite:senaite "$r"
chown senaite:senaite /data /data/filestorage /data/blobstorage /data/cache /data/instance /data/log
(cd "$r/addon" && gosu senaite python setup.py egg_info >/dev/null)
export PYTHONPATH="$r/addon:/packages/senaite.storage-2.6.0/src:/packages/senaite.databox-1.5.0/src:/packages/qrcode-6.1"
if [ ! -f /data/.ready ]; then
    gosu senaite "$r/control" run /apply-profile.py
    # A second deployment must reuse the site and its existing profiles.
    REQUIRE_EXISTING_SITE=1 gosu senaite "$r/control" run /apply-profile.py
    touch /data/.ready
fi
if [ ! -f /data/.seeded ]; then
    install -o senaite -m 0400 /recipe/seed-access "$r/seed-access"
    QA_ONLY=lims-phase2-recette gosu senaite "$r/control" run /recipe/seed.py
    touch /data/.seeded
fi
if [ "${1:-}" = "readback" ]; then
    exec gosu senaite "$r/control" run /qa-readback.py
fi
echo RECETTE_READY
exec gosu senaite "$r/control" console

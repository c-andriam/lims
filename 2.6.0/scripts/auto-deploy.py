#!/usr/bin/env python3
"""Default make target. Operate only on the identified local Compose project."""
import hashlib
import json
import os
import re
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

APP = "senaite"
PROXY = "senaite-https"
HISTORIC = "senaite_senaite_data"
PROD = "lims-trimeta"
IMAGE = "docker.io/senaite/senaite:v2.6.0"
CADDY = "docker.io/library/caddy:2.10-alpine"
ADDON = Path("addons/senaite.trimeta.samplefields")
STAMP = Path(".private/last-healthy.json")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def run(*args, capture=False, **env):
    # Only nested storage operations need the original open file description.
    # In particular, detached engine helpers must not keep the lock alive.
    nested = args[:2] in (("sh", "scripts/with-storage-lock.sh"),
                          ("sh", "scripts/backup.sh"), ("sh", "scripts/deploy-trimeta.sh"))
    proc = subprocess.run(args, check=True, close_fds=not nested,
                          stdout=subprocess.PIPE if capture else None,
                          env=dict(os.environ, **env), universal_newlines=True)
    return proc.stdout.strip() if capture else None


def inspect(engine, name):
    return json.loads(run(engine, "container", "inspect", name, capture=True))[0]


def project(info):
    labels = info["Config"].get("Labels") or {}
    return labels.get("com.docker.compose.project") or labels.get("io.podman.compose.project")


def volume(info):
    mounts = [m for m in info["Mounts"] if m["Destination"] == "/data"]
    require(len(mounts) == 1 and mounts[0].get("Name"), "Volume /data absent ou ambigu")
    return mounts[0]["Name"]


def check_writers(engine, expected):
    names = run(engine, "ps", "--filter", "volume=" + expected,
                "--format", "{{.Names}}", capture=True).splitlines()
    require(not set(names).difference([APP]), "Un autre conteneur utilise la base")


def fingerprint():
    digest = hashlib.sha256()
    paths = [Path(x) for x in ("trimeta.cfg", "compose.yml", "compose.production.yml",
                               "scripts/apply-profile.py", "scripts/secure-entrypoint.sh",
                               "scripts/protect-bootstrap-files.sh")]
    paths.extend(sorted(p for p in ADDON.rglob("*") if p.is_file()
                        and not set(p.parts).intersection({"__pycache__", ".git", "build"})
                        and not any(s.endswith(".egg-info") for s in p.parts)
                        and p.suffix not in (".pyc", ".pyo")))
    for path in paths:
        digest.update(str(path).encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def save_success(state):
    with tempfile.NamedTemporaryFile(mode="w", dir=str(STAMP.parent), delete=False) as f:
        json.dump(state, f)
    os.replace(f.name, str(STAMP))


def prepare_image(engine, image):
    if subprocess.call([engine, "image", "inspect", image],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL):
        run(engine, "pull", image)


def deploy(repair=False):
    run("sh", "scripts/with-storage-lock.sh", "--assert-held")
    engine = os.environ["ENGINE"]
    compose = shlex.split(os.environ["COMPOSE"])
    port = os.environ["SENAITE_PORT"]
    tls = os.environ["LIMS_HTTPS_PORT"]
    for value in (port, tls):
        require(value.isdigit() and 0 < int(value) <= 65535, "Port invalide")
    require(int(port) != int(tls), "Ports HTTP et HTTPS identiques")
    timeout = os.environ.get("READY_TIMEOUT", "600")
    require(timeout.isdigit() and int(timeout) > 0, "READY_TIMEOUT invalide")
    probe_timeout = os.environ.get("PROBE_TIMEOUT", "30")
    require(probe_timeout.isdigit() and int(probe_timeout) > 0, "PROBE_TIMEOUT invalide")
    probe_timeout = str(min(int(timeout), int(probe_timeout)))
    https_timeout = os.environ.get("HTTPS_TIMEOUT", "45")
    require(https_timeout.isdigit() and int(https_timeout) > 0, "HTTPS_TIMEOUT invalide")
    https_timeout = str(min(int(timeout), int(https_timeout)))
    names = run(engine, "ps", "-a", "--format", "{{.Names}}", capture=True).splitlines()
    require("trimeta-storage-senaite" not in names, "Operation de stockage incomplete")
    info = inspect(engine, APP) if APP in names else None
    volumes = run(engine, "volume", "ls", "--format", "{{.Name}}", capture=True).splitlines()
    requested = os.environ.get("COMPOSE_PROJECT_NAME")
    # A previous make may have selected a different project (e.g. limsfedora).
    # Only follow the named service bound to this checkout, never a volume guess.
    detected = project(info) if info else None
    local = requested or "260"
    if not requested and detected and detected not in (APP, PROD, local):
        labels = info["Config"]["Labels"]
        require(labels.get("com.docker.compose.service") == APP or
                labels.get("io.podman.compose.service") == APP, "Service Compose inconnu")
        local = detected
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", local), "Nom de projet incorrect")
    require(local not in (APP, PROD, "lims-existing-https"), "Projet local reserve")
    owner = project(info) if info else local
    require(owner in (local, PROD, APP), "Conteneur senaite hors projet")
    historical = owner in (PROD, APP)
    if historical:
        require(engine == "docker" and port == "8080", "Serveur historique Docker sur 8080 requis")
    if not info:
        require(HISTORIC not in volumes and "senaite-legacy" not in names,
                "Volume historique sans serveur actif. Verifier la migration avant creation")
    expected = HISTORIC if historical else local + "_senaite-data"
    if not info and STAMP.exists():
        require(json.loads(STAMP.read_text()).get("volume") == expected,
                "Volume different du dernier deploiement. Preciser COMPOSE_PROJECT_NAME")
    if repair:
        require(info and owner != APP and info["State"]["Running"],
                "Reparation HTTPS reservee a une instance Trimeta active")
    if info:
        require(expected in volumes and volume(info) == expected, "Volume /data inattendu")
        require(info["State"]["Status"] in ("running", "exited", "created", "stopped"),
                "Etat de senaite incompatible avec le deploiement")
    if expected in volumes:
        check_writers(engine, expected)
        if owner != APP:
            require(Path(".private/bootstrap-password").is_file(), "Secret existant manquant")
    elif STAMP.exists():
        raise RuntimeError("Volume du dernier deploiement absent. Verifier le projet et le moteur")
    proxy_project = "lims-existing-https" if historical else local
    proxy_info = inspect(engine, PROXY) if PROXY in names else None
    if proxy_info:
        require(project(proxy_info) == proxy_project,
                "Le proxy HTTPS appartient a un autre projet")
    if not historical and os.environ.get("TRIMETA_EXPLICIT_HOST") == "no":
        if proxy_info and "LIMS_HTTPS_HOST=127.0.0.1" in (proxy_info["Config"].get("Env") or []):
            os.environ["LIMS_HTTPS_HOST"] = "127.0.0.1"
        # Keep the historical LAN endpoint only on its actual host.
        import socket
        try:
            with socket.socket() as probe:
                probe.bind((os.environ["LIMS_HTTPS_HOST"], 0))
        except OSError:
            os.environ["LIMS_HTTPS_HOST"] = "127.0.0.1"
    host = os.environ["LIMS_HTTPS_HOST"]
    require(host and host != "0.0.0.0", "Adresse HTTPS specifique requise")
    base = compose + ["-p", PROD if historical else local, "-f", "compose.yml"]
    if historical:
        base.extend(["-f", "compose.production.yml"])
    proxy = (compose + ["-p", proxy_project, "-f", "compose.existing-https.yml"]
             if historical else base + ["-f", "compose.https.yml"])
    if owner == APP:
        require("senaite-legacy" not in names, "Migration historique deja engagee")
        run("docker", "compose", "version", capture=True)
    if owner == PROD:
        run("sh", "scripts/existing-senaite.sh", "check")
    if owner == local:
        run("sh", "scripts/check-compose-service.sh", local, APP, APP)
    run("sh", "scripts/check-compose-service.sh", proxy_project, PROXY, PROXY)
    if info and owner == local:
        mounts = {m["Destination"]: m for m in info["Mounts"]}
        addon = mounts.get("/home/senaite/senaitelims/src/" + ADDON.name)
        require(addon and addon["Source"] == str(ADDON.resolve()),
                "Le montage de l'extension ne correspond pas au depot")
    print("Projet %s, volume %s, HTTPS %s:%s" % (owner, expected, host, tls), flush=True)
    run("python3", "scripts/prepare-bootstrap.py")
    run(*base, "config", capture=True)
    run(*proxy, "config", capture=True)
    http = "http://127.0.0.1:" + port + "/senaite"
    if repair:
        run("sh", "scripts/wait-ready.sh", SITE_URL=http, READY_TIMEOUT=probe_timeout)
        prepare_image(engine, CADDY)
        run(*proxy, "up", "-d", "--no-deps", "--force-recreate", PROXY)
        run("sh", "scripts/wait-https.sh", HTTPS_HOST=host, HTTPS_PORT=tls,
            READY_TIMEOUT=https_timeout, PROXY=PROXY)
        final = inspect(engine, APP)
        require(final["Id"] == info["Id"] and final["State"]["Running"] and
                volume(final) == expected, "Instance modifiee pendant la reparation")
        print("HTTPS verifie. Aucun profil applique.")
        return
    prepare_image(engine, IMAGE)
    prepare_image(engine, CADDY)
    if owner == APP:
        require(run(engine, "inspect", "-f", "{{.Image}}", APP, capture=True) ==
                run(engine, "image", "inspect", "-f", "{{.Id}}", IMAGE, capture=True),
                "Image historique differente de SENAITE 2.6.0. Verifier avant migration")
    # Buildout may have left the bind-mounted checkout owned by a mapped UID.
    run("sh", "scripts/fix-perms.sh", TARGET=str(ADDON), QUIET="1", ENGINE=engine)
    # Compiled translations must be readable by the container user.
    mask = os.umask(0o022)
    try:
        run("make", "--no-print-directory", "i18n")
    finally:
        os.umask(mask)
    run("make", "--no-print-directory", "test-pure")
    initial = fingerprint()
    state = {"code": initial, "id": info["Id"] if info else "", "volume": expected,
             "port": port, "image": run(engine, "image", "inspect", "-f", "{{.Id}}",
                                        IMAGE, capture=True)}
    previous = json.loads(STAMP.read_text()) if STAMP.exists() else {}
    proxy_file = Path("Caddyfile.existing" if historical else "Caddyfile")
    proxy_hash = hashlib.sha256(proxy_file.read_bytes()).hexdigest()
    proxy_changed = previous.pop("proxy_hash", "") != proxy_hash
    unchanged = info and state == previous
    if owner == APP:
        print("Migration historique avec sauvegarde et interruption.", flush=True)
        run("sh", "scripts/deploy-trimeta.sh", CONFIRM="yes")
    elif unchanged:
        print("Code et profil deja verifies. Conservation du conteneur.", flush=True)
        if not info["State"]["Running"]:
            run(engine, "start", APP)
    else:
        print("Installation ou mise a jour du profil Trimeta.", flush=True)
        existed = info is not None or expected in volumes
        if STAMP.exists():
            STAMP.unlink()
        if info and info["State"]["Running"]:
            run(engine, "stop", "--time", "60", APP)
        if not info:
            run(*base, "up", "--no-start", APP)
        require(volume(inspect(engine, APP)) == expected, "Volume de destination inattendu")
        check_writers(engine, expected)
        if existed:
            # A failed probe must never be interpreted as an empty installation.
            try:
                run("sh", "scripts/backup.sh", SERVICE=APP)
            except subprocess.CalledProcessError:
                if info and info["State"]["Running"]:
                    check_writers(engine, expected)
                    helpers = run(engine, "ps", "-a", "--format", "{{.Names}}", capture=True)
                    if "trimeta-storage-senaite" not in helpers.splitlines():
                        run(engine, "start", APP)
                raise
        if info:
            run(*base, "up", "--no-start", APP)
        target = inspect(engine, APP)
        require(volume(target) == expected and not target["State"]["Running"],
                "Le volume doit avoir un seul ecrivain pendant la mise a jour")
        check_writers(engine, expected)
        run("sh", "scripts/fix-perms.sh", TARGET="addons", QUIET="1")
        args = ["run", "--rm", "--no-deps"]
        if existed:
            args.extend(["-e", "REQUIRE_EXISTING_SITE=1"])
        try:
            run(*base, *args, APP, "run", "/opt/trimeta-scripts/apply-profile.py")
        finally:
            run("sh", "scripts/fix-perms.sh", TARGET="addons", QUIET="1")
        run(*base, "up", "-d", APP)
    flags = ["--force-recreate"] if proxy_changed and PROXY in names else []
    run(*proxy, "up", "-d", "--no-deps", *flags, PROXY)
    warm = unchanged and info["State"]["Running"]
    try:
        run("sh", "scripts/wait-ready.sh", SITE_URL=http,
            READY_TIMEOUT=probe_timeout if warm else timeout)
    except subprocess.CalledProcessError:
        check_writers(engine, expected)
        run(engine, "restart", "--time", "60", APP)
        run("sh", "scripts/wait-ready.sh", SITE_URL=http)
    # The image may change ownership again during startup. Restore Git access
    # once Zope is serving, even if the subsequent TLS check fails.
    run("sh", "scripts/fix-perms.sh", TARGET=str(ADDON), QUIET="1", ENGINE=engine)
    try:
        run("sh", "scripts/wait-https.sh", HTTPS_HOST=host, HTTPS_PORT=tls,
            READY_TIMEOUT=https_timeout, PROXY=PROXY)
    except subprocess.CalledProcessError:
        print("HTTPS indisponible. Redemarrage unique de Caddy.", flush=True)
        run(engine, "restart", PROXY)
        run("sh", "scripts/wait-https.sh", HTTPS_HOST=host, HTTPS_PORT=tls,
            READY_TIMEOUT=https_timeout, PROXY=PROXY)
    final = inspect(engine, APP)
    require(final["State"]["Running"] and volume(final) == expected
            and project(final) == (PROD if historical else local)
            and inspect(engine, PROXY)["State"]["Running"], "Etat final incorrect")
    check_writers(engine, expected)
    if historical:
        run("sh", "scripts/existing-senaite.sh", "check")
    require(initial == fingerprint(), "Code modifie pendant le deploiement. Relancer make")
    state["id"] = final["Id"]
    state["proxy_hash"] = proxy_hash
    save_success(state)
    print("Deploiement verifie : https://%s:%s/senaite/" % (host, tls))


if __name__ == "__main__":
    try:
        deploy(sys.argv[1:] == ["repair-https"])
    except KeyboardInterrupt:
        print("\nInterruption demandee. Verifier make ps. Si HTTP fonctionne, lancer make repair-https.", file=sys.stderr)
        sys.exit(130)
    except (OSError, KeyError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit("Deploiement interrompu : %s" % exc)

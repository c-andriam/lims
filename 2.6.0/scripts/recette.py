#!/usr/bin/env python3
"""Operator-initiated GET probes. No redirects, environment proxies or stored login."""
import base64
import getpass
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import runpy
import ssl
import subprocess
import sys
import warnings

ROUTES = ("@@overview-controlpanel", "setup/sampletypes", "bika_setup/bika_analysisservices",
          "bika_setup/bika_labcontacts", "clients", "samples", "worksheets",
          "trimeta-dashboard", "@@trimeta-inventory", "@@trimeta-audit", "@@trimeta-excel-log")


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def check_installation(engine):
    deploy = runpy.run_path("scripts/auto-deploy.py")
    state = json.loads(deploy["STAMP"].read_text())
    app, proxy = (deploy["inspect"](engine, deploy[key]) for key in ("APP", "PROXY"))
    check(app["State"]["Running"] and proxy["State"]["Running"], "Service arrêté.")
    check(state["id"] == app["Id"] and state["volume"] == deploy["volume"](app),
          "Conteneur ou volume différent du dernier déploiement vérifié.")
    check(state["code"] == deploy["fingerprint"](), "Le code a changé depuis le déploiement.")
    mounts = [m["Source"] for m in proxy["Mounts"] if m["Destination"] == "/etc/caddy/Caddyfile"]
    check(len(mounts) == 1 and Path(mounts[0]).resolve() in
          [Path(p).resolve() for p in ("Caddyfile", "Caddyfile.existing")],
          "Le proxy ne provient pas de ce dépôt.")
    check(hashlib.sha256(Path(mounts[0]).read_bytes()).hexdigest() == state["proxy_hash"],
          "Configuration HTTPS modifiée.")
    config = dict(item.split("=", 1) for item in proxy["Config"]["Env"] if "=" in item)
    host = str(ipaddress.IPv4Address(config["LIMS_HTTPS_HOST"]))
    port = int(config["LIMS_HTTPS_PORT"])
    check(0 < port <= 65535 and host != "0.0.0.0", "Adresse HTTPS invalide.")
    ca = subprocess.check_output([engine, "exec", deploy["PROXY"], "cat",
                                  "/data/caddy/pki/authorities/local/root.crt"], timeout=15)
    return host, port, ssl.create_default_context(cadata=ca.decode("ascii"))


def probe(host, port, ctx, route, auth=None):
    conn = http.client.HTTPSConnection(host, port, timeout=20, context=ctx)
    try:
        conn.request("GET", "/senaite/" + route, headers={"Authorization": auth} if auth else {})
        response = conn.getresponse()
        body = response.read(2097152)
        if response.status != 200:
            return "HTTP %s" % response.status + (" (view/pil)" if b"view/pil" in body else "")
        if response.headers.get_content_type() != "text/html" or not body.strip():
            return "Réponse inattendue"
        if b"Traceback (innermost last)" in body or b"Traceback (most recent call last)" in body:
            return "Erreur applicative"
        if (b'name="__ac_password"' in body or b"name='__ac_password'" in body) != (auth is None):
            return "Authentification à vérifier"
        return "OK"
    finally:
        conn.close()


def main():
    host, port, ctx = check_installation(os.environ["ENGINE"])
    print("Installation vérifiée. https://%s:%d/senaite/" % (host, port))
    check(probe(host, port, ctx, "login_form") == "OK", "Connexion HTTPS indisponible.")
    check(sys.stdin.isatty(), "Terminal interactif requis.")
    user = input("Compte administrateur local : ").strip()
    check(user and ":" not in user, "Identifiant invalide.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Mot de passe (non enregistré) : ")
    check(password, "Mot de passe vide.")
    auth = "Basic " + base64.b64encode((user + ":" + password).encode()).decode()
    failed = []
    for route in ROUTES:
        result = probe(host, port, ctx, route, auth)
        print("%s  %s" % (route, result))
        if result != "OK":
            failed.append(route)
            if result in ("HTTP 401", "HTTP 403", "Authentification à vérifier") or result.startswith("HTTP 3"):
                break
    check(not failed, "Recette incomplète. Vérifier les écrans signalés.")
    print("Écrans accessibles. Vérifier séparément droits, catalogue et restauration.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError,
            http.client.HTTPException, EOFError, getpass.GetPassWarning, KeyboardInterrupt) as error:
        sys.exit("Recette interrompue. " + (str(error) if isinstance(error, RuntimeError)
                                           else type(error).__name__))

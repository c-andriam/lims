# -*- coding: utf-8 -*-
"""File de qualification exclusivement simulee; aucun transport SMTP."""
from __future__ import unicode_literals
import hashlib
import re
from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.inventory import require
from senaite.trimeta.samplefields.audit import text_field
from senaite.trimeta.samplefields.metrology import date_only
from senaite.trimeta.samplefields.notifications import notification_key

RESULTS = ("simulated_success", "failed_before_send", "uncertain")


def fresh():
    return dict(mode="simulation", revision=0, items={}, journal={})


def identifier(alert, day, route):
    require(isinstance(route, string_types) and re.match(r"^[a-zA-Z0-9_-]{1,64}\Z", route),
            "Route de simulation invalide.")
    key = notification_key(alert, day)
    return hashlib.sha256((key+":"+route).encode("ascii")).hexdigest()


def guard(store, expected, actor):
    require(store.get("mode") == "simulation", "Simulation uniquement.")
    require(expected == store["revision"] and expected < 99999999, "Revision perimee.")
    require(bool(actor), "Auteur requis.")


def write(store, old, new, actor, now):
    number = store["revision"] + 1
    require(number not in store["journal"], "Conflit journal.")
    new = dict(new, revision=number)
    store["journal"][number] = dict(number=number, id=new["id"], actor=actor,
                                    date=now, before=dict(old) if old else None,
                                    after=dict(new))
    store["items"][new["id"]] = new
    store["revision"] = number
    return new


def enqueue(store, alert, day, route, expected, actor, now):
    guard(store, expected, actor)
    key = identifier(alert, day, route)
    old = store["items"].get(key)
    if old is not None:
        return old
    # Store only the minimum identifying facts, not URL, names or addresses.
    snapshot = (alert["category"], alert["reference"], alert["state_code"],
                alert.get("date") or "")
    return write(store, None, dict(id=key, route=route, day=date_only(day).isoformat(),
                 alert=snapshot, state="queued", attempts=0, token="", reason=""),
                 actor, now)


def claim(store, key, expected, token, max_attempts, actor, now):
    guard(store, expected, actor)
    require(type(max_attempts) is int and 1 <= max_attempts <= 10, "Limite invalide.")
    require(isinstance(token, string_types) and re.match(r"^[a-f0-9]{32}\Z", token),
            "Jeton invalide.")
    old = store["items"].get(key)
    require(old and old["state"] in ("queued", "failed_before_send"), "Tentative interdite.")
    require(old["attempts"] < max_attempts, "Limite de tentatives atteinte.")
    require(not any(event["after"]["token"] == token for event in store["journal"].values()),
            "Jeton deja utilise.")
    return write(store, old, dict(old, state="in_flight", token=token,
                                  attempts=old["attempts"]+1, reason=""), actor, now)


def finish(store, key, expected, token, result, reason, actor, now):
    guard(store, expected, actor)
    old = store["items"].get(key)
    require(old and old["state"] == "in_flight" and old["token"] == token,
            "Tentative absente ou perimee.")
    require(result in RESULTS, "Resultat invalide.")
    reason = text_field(reason, 512, result != "simulated_success")
    return write(store, old, dict(old, state=result, reason=reason), actor, now)


def abandon(store, key, expected, token, reason, actor, now):
    """Un travail interrompu est incertain, jamais remis en file automatiquement."""
    return finish(store, key, expected, token, "uncertain", reason, actor, now)

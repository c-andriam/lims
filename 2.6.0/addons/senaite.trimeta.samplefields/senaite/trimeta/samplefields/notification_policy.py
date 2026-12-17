# -*- coding: utf-8 -*-
"""Politique de planification pure, limitee a une destination fictive."""
from __future__ import unicode_literals
import datetime
from senaite.trimeta.samplefields.notifications import CATEGORIES, prepare_digest
from senaite.trimeta.samplefields.notification_queue import identifier
from senaite.trimeta.samplefields.inventory import require

FIELDS = frozenset(("mode", "enabled", "hour", "minute", "window_minutes",
                    "weekdays", "horizon", "max_attempts", "categories", "route"))


def defaults():
    return dict(mode="simulation", enabled=False, hour=8, minute=0,
                window_minutes=15, weekdays=(0, 1, 2, 3, 4),
                horizon=30, max_attempts=3, categories=(), route="qa_sink")


def integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def selection(values, allowed):
    require(isinstance(values, (list, tuple)), "Selection invalide.")
    require(all(value in allowed for value in values), "Selection inconnue.")
    require(len(set(values)) == len(values), "Selection en double.")
    return tuple(values)


def validate(policy):
    require(isinstance(policy, dict) and set(policy) == FIELDS, "Politique invalide.")
    require(policy["mode"] == "simulation" and policy["route"] == "qa_sink",
            "Destination de recette uniquement.")
    require(type(policy["enabled"]) is bool, "Activation invalide.")
    for key, minimum, maximum in (("hour", 0, 23), ("minute", 0, 59),
                                  ("window_minutes", 1, 60),
                                  ("horizon", 0, 90), ("max_attempts", 1, 10)):
        require(integer(policy[key], minimum, maximum), "Parametre hors limites.")
    days = selection(policy["weekdays"], tuple(range(7)))
    require(all(type(day) is int for day in days), "Jour invalide.")
    cats = selection(policy["categories"], CATEGORIES)
    require(not policy["enabled"] or (days and cats), "Politique active sans selection.")
    require(policy["hour"] * 60 + policy["minute"] + policy["window_minutes"] <= 1440,
            "Fenetre traversant minuit interdite.")
    return dict(policy, weekdays=days, categories=cats)


def slot(policy, utc_now):
    """Horloge UTC explicite, conversion fixe UTC+3 pour Madagascar.

    Pas de rattrapage hors fenetre. Aucun service d'horloge ou ordonnanceur.
    """
    policy = validate(policy)
    require(isinstance(utc_now, datetime.datetime) and utc_now.tzinfo is None,
            "Horloge UTC naive explicite requise.")
    if not policy["enabled"]:
        return None
    local = utc_now + datetime.timedelta(hours=3)
    minute = local.hour * 60 + local.minute
    start = policy["hour"] * 60 + policy["minute"]
    if local.weekday() not in policy["weekdays"]:
        return None
    if not start <= minute < start + policy["window_minutes"]:
        return None
    return local.date().isoformat()


def next_slot(policy, utc_now):
    """Prochain instant eligible, UTC; maintenant si la fenetre est ouverte."""
    policy = validate(policy)
    current = slot(policy, utc_now)
    if not policy["enabled"]:
        return None
    if current is not None:
        return utc_now
    offset = datetime.timedelta(hours=3)
    local = utc_now + offset
    for delta in range(8):
        day = local.date() + datetime.timedelta(days=delta)
        start = datetime.datetime.combine(day, datetime.time(policy["hour"], policy["minute"]))
        if day.weekday() in policy["weekdays"] and start >= local:
            return start - offset
    return None


def plan(policy, utc_now, rows, authorized_categories, existing_ids=()):
    """Plan de simulation, a partir de donnees deja autorisees.

    authorized_categories doit etre fourni par une couche de confiance.
    Ne collecte pas les donnees, ne reserve pas, ne transmet rien.
    """
    policy = validate(policy)
    day = slot(policy, utc_now)
    if day is None:
        return []
    allowed = set(selection(authorized_categories, CATEGORIES))
    enabled = allowed.intersection(policy["categories"])
    candidates = [row for row in rows if row.get("category") in enabled]
    existing = set(existing_ids)
    result = []
    for row in prepare_digest(candidates, day):
        key = identifier(row, day, policy["route"])
        if key in existing:
            continue
        existing.add(key)
        # No name, email address, URL or message content is copied.
        result.append(dict(id=key, day=day, route=policy["route"],
                           category=row["category"], reference=row["reference"],
                           state_code=row["state_code"], date=row.get("date") or "",
                           max_attempts=policy["max_attempts"]))
    return result

# -*- coding: utf-8 -*-
"""Registre audit: validation et transitions sans dependance Zope."""
from __future__ import unicode_literals
import re
import unicodedata
from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.metrology import date_only
from senaite.trimeta.samplefields.inventory import Refused, require

FIELDS = ("date", "auditor", "audited", "observation", "finding",
          "recommendation", "next_date")
WRITERS = frozenset(("Manager", "LabManager"))
READERS = WRITERS | frozenset(("Analyst", "Verifier", "Publisher", "LabClerk", "StockManager"))
EXTERNAL = frozenset(("Anonymous", "Client", "ClientGuest", "RegulatoryInspector"))


def access(roles, actor):
    roles = set(roles)
    if not actor or "Authenticated" not in roles or EXTERNAL.intersection(roles):
        return None
    if WRITERS.intersection(roles):
        return "manage"
    if READERS.intersection(roles):
        return "read"
    return None


def text_field(value, limit, mandatory=False):
    require(isinstance(value, string_types), "Texte invalide.")
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8")
        except UnicodeError:
            raise Refused("Texte invalide.")
    value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    require(len(value) <= limit and (value or not mandatory), "Champ vide ou trop long.")
    require(not any(unicodedata.category(c).startswith("C") and c not in "\n\t"
                    for c in value), "Caractere interdit.")
    return value


def calendar(value, mandatory=False):
    value = text_field(value, 10, mandatory)
    if not value:
        return ""
    try:
        return date_only(value).isoformat()
    except ValueError:
        raise Refused("Date invalide.")


def audit_id(value):
    require(isinstance(value, string_types) and re.match(r"^AUD-[0-9]{8}\Z", value),
            "Reference audit invalide.")
    return value


def transition(old, payload, actor, now, revision):
    """Retourne une nouvelle fiche; ne modifie jamais les anciennes versions."""
    require(not old or not old.get("closure"), "Audit cloture.")
    require(set(payload) == set(FIELDS), "Champs audit invalides.")
    require(actor and 1 <= revision <= 99999999, "Revision ou auteur invalide.")
    date = calendar(payload["date"], True)
    next_date = calendar(payload["next_date"])
    require(not next_date or next_date >= date, "Le prochain audit precede cet audit.")
    values = dict(date=date, next_date=next_date,
                  auditor=text_field(payload["auditor"], 200, True),
                  audited=text_field(payload["audited"], 200, True),
                  observation=text_field(payload["observation"], 4000),
                  finding=text_field(payload["finding"], 4000),
                  recommendation=text_field(payload["recommendation"], 4000))
    if old:
        require(any(old[key] != values[key] for key in FIELDS), "Aucune modification.")
    values.update(id=old["id"] if old else "AUD-%08d" % revision,
                  created_by=old["created_by"] if old else actor,
                  created_at=old["created_at"] if old else now,
                  updated_by=actor, updated_at=now,
                  revision=revision)
    return values


def close(old, actions, reason, actor, now, revision):
    require(old and not old.get("closure"), "Audit absent ou deja cloture.")
    require(actor, "Auteur requis.")
    linked = [row for row in actions if row["audit_id"] == old["id"]]
    require(not old["finding"] or linked, "Un ecart exige une action corrective.")
    require(all(row["progress"] == 100 and
                (row.get("verification") or {}).get("outcome") == "effective"
                for row in linked), "Toutes les actions doivent etre efficaces.")
    return dict(old, revision=revision, updated_by=actor, updated_at=now,
                closure=dict(actor=actor, date=now, reason=text_field(reason, 4000, True),
                             actions=tuple(sorted((row["id"], row["revision"]) for row in linked))))


def event(old, new):
    return dict(number=new["revision"], id=new["id"],
                actor=new["updated_by"], date=new["updated_at"],
                before=dict(old) if old else None, after=dict(new))

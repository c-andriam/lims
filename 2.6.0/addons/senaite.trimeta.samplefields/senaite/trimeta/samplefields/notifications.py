# -*- coding: utf-8 -*-
"""Preparation de notifications, sans transport ni ecriture."""
from __future__ import unicode_literals
import hashlib
import json
from senaite.trimeta.samplefields.metrology import date_only, deadline
from senaite.trimeta.samplefields.inventory import require

CATEGORIES = ("stock", "certificate", "calibration", "audit", "corrective", "verification")
STATES = ("empty", "low", "overdue", "due", "upcoming", "not_started",
          "missing", "verification_pending", "ineffective")


def quality_alerts(audits, actions, today, horizon):
    result = []
    by_id = dict((row["id"], row) for row in audits)
    for row in by_id.values():
        if not row.get("next_date"):
            continue
        state = deadline(row["next_date"], today, horizon)
        if state in ("overdue", "due", "upcoming"):
            result.append(dict(category="audit", reference=row["id"],
                               state_code=state, date=row["next_date"],
                               title=row["audited"], parent=row["id"]))
    for row in actions:
        parent = by_id.get(row["audit_id"])
        if parent is None or parent.get("closure"):
            continue
        verification = row.get("verification") or {}
        if verification.get("outcome") == "effective":
            continue
        if verification.get("outcome") == "ineffective":
            state = "ineffective"
        elif row["progress"] == 100:
            state = "verification_pending"
        else:
            state = deadline(row["due"], today, horizon)
            if state not in ("overdue", "due", "upcoming"):
                continue
        result.append(dict(category="corrective", reference=row["id"],
                           state_code=state, date=row["due"],
                           title=row["title"], parent=row["audit_id"]))
    return result


def notification_key(row, day):
    """Cle stable par jour, evenement et etat; aucune donnee de destinataire."""
    require(row["category"] in CATEGORIES and row["state_code"] in STATES,
            "Categorie ou etat inconnu.")
    require(bool(row["reference"]), "Reference requise.")
    date = row.get("date") or ""
    if date:
        date = date_only(date).isoformat()
    fields = [date_only(day).isoformat(), row["category"], row["reference"],
              row["state_code"], date]
    return hashlib.sha256(json.dumps(fields, ensure_ascii=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def prepare_digest(rows, day, previous_keys=()):
    """Plan pur: deduplique la liste et exclut les cles fournies par l'appelant.

    previous_keys doit provenir d'un futur registre d'envoi confirme.
    Cette fonction ne reserve ni ne marque une notification comme envoyee.
    """
    seen = set(previous_keys)
    result = []
    for row in rows:
        key = notification_key(row, day)
        if key in seen:
            continue
        seen.add(key)
        result.append(dict(row, key=key))
    result.sort(key=lambda row: (CATEGORIES.index(row["category"]),
                                  row.get("date") or "", row["reference"],
                                  row["state_code"]))
    return result

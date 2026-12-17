# -*- coding: utf-8 -*-
"""Actions correctives associees a un audit; aucune approbation implicite."""
from __future__ import unicode_literals
import re
import datetime
from senaite.trimeta.samplefields.audit import text_field, calendar, audit_id
from senaite.trimeta.samplefields.inventory import require
from senaite.trimeta.samplefields.metrology import date_only
from senaite.trimeta.samplefields.compat import string_types

FIELDS = ("title", "responsible", "start", "due", "progress", "evidence")


def action_id(value):
    require(isinstance(value, string_types) and re.match(r"^ACT-[0-9]{8}\Z", value),
            "Reference action invalide.")
    return value


def transition(old, parent, payload, actor, now, revision):
    require(set(payload) == set(FIELDS), "Champs action invalides.")
    audit_id(parent)
    require(actor and 1 <= revision <= 99999999, "Revision ou auteur invalide.")
    require(not old or old["audit_id"] == parent, "Audit rattache verrouille.")
    start = calendar(payload["start"], True)
    due = calendar(payload["due"], True)
    require(start <= due, "Echeance anterieure au debut.")
    raw = payload["progress"]
    require(isinstance(raw, string_types) and re.match(r"^[0-9]{1,3}\Z", raw),
            "Avancement invalide.")
    progress = int(raw)
    require(0 <= progress <= 100, "Avancement hors limites.")
    evidence = text_field(payload["evidence"], 4000)
    require(progress != 100 or evidence, "Justification requise a 100 %.")
    values = dict(title=text_field(payload["title"], 200, True),
                  responsible=text_field(payload["responsible"], 200, True),
                  start=start, due=due, progress=progress, evidence=evidence)
    if old:
        require(any(old[key] != values[key] for key in FIELDS), "Aucune modification.")
    values.update(id=old["id"] if old else "ACT-%08d" % revision,
                  audit_id=parent, revision=revision,
                  created_by=old["created_by"] if old else actor,
                  created_at=old["created_at"] if old else now,
                  updated_by=actor, updated_at=now)
    return values


def verify(old, outcome, reason, actor, now, revision):
    require(old and old["progress"] == 100, "Realisation a 100 % requise.")
    require(1 <= revision <= 99999999, "Revision hors limites.")
    require(not old.get("verification"), "Verification deja enregistree.")
    require(actor and actor not in (old["created_by"], old["updated_by"]),
            "Un autre gestionnaire doit verifier l'efficacite.")
    require(outcome in ("effective", "ineffective"), "Decision invalide.")
    reason = text_field(reason, 4000, True)
    return dict(old, revision=revision, updated_by=actor, updated_at=now,
                verification=dict(outcome=outcome, reason=reason,
                                  actor=actor, date=now, source_revision=old["revision"]))


def status(row, today):
    if row.get("verification"):
        return row["verification"]["outcome"]
    if row["progress"] == 100:
        return "declared_complete"
    if date_only(row["due"]) < date_only(today):
        return "overdue"
    return "in_progress" if row["progress"] else "planned"


def gantt(row, window, days=90):
    """Barre inclusive, tronquee a la fenetre; aucune valeur CSS utilisateur."""
    require(type(days) is int and 1 <= days <= 366, "Horizon invalide.")
    start = date_only(window)
    end = start + datetime.timedelta(days=days-1)
    left, right = date_only(row["start"]), date_only(row["due"])
    if right < start or left > end:
        return None
    offset = (max(left, start)-start).days
    length = (min(right, end)-max(left, start)).days + 1
    return dict(left=offset*100.0/days, width=length*100.0/days,
                clipped_left=left < start, clipped_right=right > end)

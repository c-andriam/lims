# -*- coding: utf-8 -*-
"""Alertes consultatives, sans commande, notification ni mutation."""
from senaite.trimeta.samplefields import inventory as inv
from senaite.trimeta.samplefields.metrology import date_only, deadline


def purchase_alert(row):
    """Ne pas confondre appareil en service et stock epuise."""
    if row.get("instrument_uid"):
        return None
    if row["kind"] == "equipment" and row["balance"] + row["issued"] > row["minimum"]:
        return None
    if row["kind"] == "equipment":
        available = row["balance"] + row["issued"]
    else:
        available = row["balance"]
    if not available:
        return "empty"
    if available <= row["minimum"]:
        return "low"
    return None


def certificate_status(periods, today, horizon):
    """Retenir la validite la plus longue des certificats visibles.

    Un certificat futur ne couvre pas la date presente. Les periodes
    incoherentes ne doivent pas masquer un certificat actuellement valide.
    """
    current = date_only(today)
    started, future = [], []
    for start, end in periods:
        if not start or not end:
            continue
        try:
            start, end = date_only(start), date_only(end)
        except ValueError:
            continue
        if end < start:
            continue
        if start <= current:
            started.append(end)
        else:
            future.append(start)
    if started:
        end = max(started)
        return deadline(end, current, horizon), end.isoformat()
    if future:
        return "not_started", min(future).isoformat()
    return "missing", ""


def verification_alert(instrument, today, horizon):
    field = instrument.getField("TrimetaNextVerification")
    if field is None or not field.checkPermission("view", instrument):
        return None
    value = field.get(instrument)
    if not value:
        return None
    due = value.asdatetime().date()
    state = deadline(due, today, horizon)
    if state != "future":
        return dict(category="verification", state_code=state, date=due.isoformat(),
                    urgent=state in ("due", "overdue"))
    return None


def planned_calibrations(starts, today, horizon):
    """Dates de debut planifiees, pas des echeances deduites de l'historique."""
    dates = set()
    for start in starts:
        if start:
            state = deadline(start, today, horizon)
            if state in ("due", "upcoming"):
                dates.add(date_only(start).isoformat())
    return sorted(dates)

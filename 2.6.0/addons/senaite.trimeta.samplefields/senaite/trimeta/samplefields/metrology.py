# -*- coding: utf-8 -*-
"""Regles metrologiques consultatives, sans mutation ni decision de workflow."""
import datetime

from senaite.trimeta.samplefields.compat import string_types, to_text
from senaite.trimeta.samplefields.dashboard.results import to_number
from senaite.trimeta.samplefields.worksheet.quality import classify


def blank(value):
    return value is None or (isinstance(value, string_types) and not value.strip())


def assess(target, measured, unit, lower, upper):
    """Comparer seulement une mesure et des bornes explicites dans la meme unite.

    Aucune tolerance deduite de la cible. Les limites inclusives sont une
    regle de comparaison consultative, pas une approbation metrologique.
    """
    values = (target, measured, lower, upper)
    if any(not blank(value) and to_number(value) is None for value in values):
        return "invalid"
    if not isinstance(unit, string_types) or not unit.strip():
        return "missing"
    if any(blank(value) for value in (target, lower, upper)):
        return "missing"
    nominal, low, high = (to_number(value) for value in (target, lower, upper))
    if low > high or not low <= nominal <= high:
        return "invalid"
    if blank(measured):
        return "pending"
    return classify(measured, {"min": lower, "max": upper})


def date_only(value):
    """Refuser les heures, dates ambigues et valeurs invalides."""
    if isinstance(value, datetime.datetime):
        raise ValueError("Calendar date required")
    if isinstance(value, datetime.date):
        return value
    if not isinstance(value, string_types):
        raise ValueError("Calendar date required")
    parsed = datetime.datetime.strptime(to_text(value), "%Y-%m-%d").date()
    if parsed.isoformat() != value:
        raise ValueError("ISO calendar date required")
    return parsed


def deadline(due, today, advance_days):
    """Etat consultatif, horizon fourni explicitement par l'appelant."""
    if type(advance_days) is not int or not 0 <= advance_days <= 3660:
        raise ValueError("Invalid reminder horizon")
    current = date_only(today)
    if blank(due):
        return "missing"
    remaining = (date_only(due) - current).days
    if remaining < 0:
        return "overdue"
    if remaining == 0:
        return "due"
    return "upcoming" if remaining <= advance_days else "future"

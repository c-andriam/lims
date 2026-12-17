# -*- coding: utf-8 -*-
"""Controle des dates civiles d'extraction, sans inferer une heure."""
import datetime

FIELDS = ("ExtractionDate", "ExtractionEndDate")


def civil(value):
    if value is None or value == "":
        return None
    # DateTime Zope et datetime exposent strftime. Pas de conversion UTC
    # d'une date d'operation saisie sans heure.
    text = value.strftime("%Y-%m-%d")
    return datetime.datetime.strptime(text, "%Y-%m-%d").date()


def error(start, end):
    start, end = civil(start), civil(end)
    if end is None:
        return None
    if start is None:
        return "Extraction start date required when end date is provided."
    if end < start:
        return "Extraction end date cannot precede start date."
    return None


def sample_error(sample, changes=None):
    changes = changes or {}
    values = [changes[name] if name in changes else sample.getField(name).get(sample)
              for name in FIELDS]
    return error(*values)

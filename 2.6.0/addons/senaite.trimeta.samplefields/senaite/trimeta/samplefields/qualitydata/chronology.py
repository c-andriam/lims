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


# Per-sample traceability, not a live reference to mutable stock records.
SOLVENT_PREFIXES = ("Ethanol", "Acetonitrile", "HPLCWater", "Isopropanol")
SOLVENT_FIELDS = tuple(prefix + suffix for prefix in SOLVENT_PREFIXES
                       for suffix in ("Lot", "ManufactureDate", "ExpiryDate"))
VALIDATED_FIELDS = FIELDS + SOLVENT_FIELDS


def validation_errors(sample, changes=None, names=None):
    """Validate projected values for touched operations only."""
    changes = changes or {}
    names = set(VALIDATED_FIELDS if names is None else names)

    def value(name):
        return changes[name] if name in changes else sample.getField(name).get(sample)

    errors = {}
    if names.intersection(FIELDS):
        message = sample_error(sample, changes)
        if message:
            errors["ExtractionEndDate"] = message
    for prefix in SOLVENT_PREFIXES:
        lot, made, expiry = (prefix + suffix for suffix in
                             ("Lot", "ManufactureDate", "ExpiryDate"))
        if not names.intersection((lot, made, expiry)):
            continue
        manufacture, expiration = civil(value(made)), civil(value(expiry))
        if (manufacture or expiration) and not (value(lot) or "").strip():
            errors[lot] = "Solvent lot required when dates are provided."
        if manufacture and expiration and expiration < manufacture:
            errors[expiry] = "Solvent expiry date cannot precede manufacture date."
    return errors

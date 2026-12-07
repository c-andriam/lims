# -*- coding: utf-8 -*-
"""Deterministic fingerprint of trusted scientific data."""

import hashlib
import json

try:
    TEXT_TYPE = unicode
    INTEGER_TYPES = (int, long)
except NameError:
    TEXT_TYPE = str
    INTEGER_TYPES = (int,)


def normalize_text(value):
    if isinstance(value, TEXT_TYPE):
        return value

    if isinstance(value, bytes):
        return value.decode("utf-8", "strict")

    raise ValueError("Invalid text value")


def normalize(value):
    """Normalize supported values without losing numeric precision."""

    if value is None or isinstance(value, bool):
        return value

    if isinstance(value, INTEGER_TYPES):
        return value

    if isinstance(value, (TEXT_TYPE, bytes)):
        return normalize_text(value)

    if isinstance(value, (list, tuple)):
        return [normalize(item) for item in value]

    if isinstance(value, dict):
        result = {}

        for key, item in value.items():
            key = normalize_text(key)

            if key in result:
                raise ValueError("Duplicate normalized key")

            result[key] = normalize(item)

        return result

    raise ValueError("Unsupported scientific value")


def scientific_fingerprint(payload):
    """Return SHA-256 of a canonical scientific payload."""

    if not isinstance(payload, dict) or not payload:
        raise ValueError("Missing scientific payload")

    canonical = json.dumps(
        normalize(payload),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )

    return hashlib.sha256(
        canonical.encode("ascii")
    ).hexdigest()

# -*- coding: utf-8 -*-
"""Shared native calculation definitions. No site access or result writes."""
import re

try:
    TEXT = basestring
except NameError:
    TEXT = str

ANALYTES = ("vanilline", "phb", "acide_vanillique", "acide_phb")
RATIOS = (
    ("J32", "vanilline", "phb"),
    ("J33", "acide_vanillique", "phb"),
    ("J34", "acide_phb", "phb"),
    ("J35", "vanilline", "acide_vanillique"),
    ("J36", "vanilline", "acide_phb"),
)
KEYWORD = re.compile(r"\A[A-Za-z][A-Za-z0-9_]*\Z")


def build_plan(keywords):
    """Require explicit distinct native keywords; never write to SENAITE."""
    expected = set(ANALYTES) | set(row[0] for row in RATIOS)
    if set(keywords) != expected:
        raise ValueError("Expected four source and five derived service keywords")
    values = list(keywords.values())
    if any(not isinstance(value, TEXT) or not KEYWORD.match(value)
           for value in values):
        raise ValueError("Use ASCII service keywords: letters, digits, underscore")
    if len(set(value.lower() for value in values)) != len(values):
        raise ValueError("Source and derived keywords must be distinct")
    return [dict(cell=cell, keyword=keywords[cell],
                 numerator=keywords[numerator], denominator=keywords[denominator],
                 formula="[{}] / [{}]".format(keywords[numerator], keywords[denominator]))
            for cell, numerator, denominator in RATIOS]

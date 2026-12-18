# -*- coding: utf-8 -*-
"""Build a read-only native SENAITE calculation plan for J32-J36."""
from __future__ import print_function

import argparse
import json
import re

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
    if any(not isinstance(value, str) or not KEYWORD.match(value)
           for value in values):
        raise ValueError("Use ASCII service keywords: letters, digits, underscore")
    if len(set(value.lower() for value in values)) != len(values):
        raise ValueError("Source and derived keywords must be distinct")
    return [dict(cell=cell, keyword=keywords[cell],
                 numerator=keywords[numerator], denominator=keywords[denominator],
                 formula="[{}] / [{}]".format(keywords[numerator], keywords[denominator]))
            for cell, numerator, denominator in RATIOS]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mapping", help="JSON mapping of native service keywords")
    args = parser.parse_args()
    try:
        with open(args.mapping) as stream:
            keywords = json.load(stream, object_pairs_hook=unique_mapping)
        if not isinstance(keywords, dict):
            raise ValueError("Mapping must be a JSON object")
        plan = build_plan(keywords)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(plan, indent=2, sort_keys=True))


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate mapping key: {}".format(key))
        result[key] = value
    return result


if __name__ == "__main__":
    main()

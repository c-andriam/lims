# -*- coding: utf-8 -*-
"""Build a read-only native SENAITE calculation plan for J32-J36."""
from __future__ import print_function

import argparse
import json
import os
import runpy

# Load the dependency-free module without importing Plone on the CLI.
_source = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "addons",
                       "senaite.trimeta.samplefields", "senaite", "trimeta",
                       "samplefields", "coa", "ratios.py")
build_plan = runpy.run_path(_source)["build_plan"]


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

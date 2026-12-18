# -*- coding: utf-8 -*-
"""Read-only site check for bin/instance run. No network calls or commits."""
from __future__ import print_function

import json
import os
import re
import transaction
from zope.component.hooks import getSite, setSite

from senaite.trimeta.samplefields.coa.ratios import check_catalog
from senaite.trimeta.samplefields.defaults import get_setup_folder


def unique_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("Duplicate mapping key")
        result[name] = value
    return result


def check_site(application):
    site_id = os.environ["TRIMETA_SITE_ID"]
    if not re.match(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*\Z", site_id):
        raise ValueError("Invalid site ID")
    with open(os.environ["TRIMETA_RATIO_MAPPING"], "rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Mapping exceeds 64 KiB")
    mapping = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if not isinstance(mapping, dict):
        raise ValueError("Expected a JSON object")
    site = application[site_id]
    setSite(site)
    folder = get_setup_folder(site, "analysisservices")
    if folder is None:
        raise ValueError("Analysis service folder unavailable")
    return check_catalog(mapping, folder)


previous = getSite()
try:
    states = check_site(app)
    print(json.dumps(states, sort_keys=True))
    if set(states.values()) != {"configured"}:
        raise ValueError("Ratio configuration incomplete")
finally:
    setSite(previous)
    transaction.abort()

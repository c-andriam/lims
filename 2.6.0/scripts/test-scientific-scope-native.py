# -*- coding: utf-8 -*-

import inspect
import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from bika.lims import api

from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
    required_verification_counts,
)
from senaite.trimeta.samplefields.security.snapshot import (
    analysis_graph_fingerprint,
)

app = makerequest(app)
site = app["senaite"]

admin = app.acl_users.getUserById("admin")
assert admin is not None

newSecurityManager(None, admin.__of__(app.acl_users))
setSite(site)

try:
    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest"
    )

    assert brains

    total = 0

    for brain in brains:
        sample = api.get_object(brain)

        analyses = resolve_sample_analyses(sample)
        requirements = required_verification_counts(analyses)

        assert len(requirements) == len(analyses)

        first = analysis_graph_fingerprint(analyses)

        second = analysis_graph_fingerprint(
            tuple(reversed(analyses))
        )

        assert first == second

        total += len(analyses)

        print("[PASS] %s | %d analyses | scope and fingerprint" % (
            sample.getId(), len(analyses)
        ))

    print("Samples qualified: %d" % len(brains))
    print("Analyses qualified: %d" % total)

    print("\n===== NATIVE getAnalyses IMPLEMENTATION =====")

    print(inspect.getsource(sample.getAnalyses))

    print("NATIVE SCIENTIFIC SCOPE : OK")

finally:
    transaction.abort()
    setSite(None)
    app.REQUEST.close()

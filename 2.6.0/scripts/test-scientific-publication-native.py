# -*- coding: utf-8 -*-

import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from bika.lims import api

from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    analysis_graph_fingerprint,
)

from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    approve,
    advance_revision,
    current_approval,
)

from senaite.trimeta.samplefields.security.publication import (
    publication_approval_valid,
)

app = makerequest(app)
site = app["senaite"]

user = app.acl_users.getUserById("admin")
assert user is not None

newSecurityManager(None, user.__of__(app.acl_users))
setSite(site)

try:
    tested = False

    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest"
    )

    for brain in brains:
        sample = api.get_object(brain)

        analyses = [
            api.get_object(item)
            for item in sample.getAnalyses()
        ]

        for analysis in analyses:
            if analysis.getResultType() != "numeric":
                continue

            original = analysis_graph_fingerprint(analyses)
            checkpoint = transaction.savepoint(optimistic=True)

            field = analysis.getField("Result")
            field.set(analysis, "0.0266666666666667")

            hash_a = analysis_graph_fingerprint(analyses)

            def valid(state="verified",
                      contributors=("ANA-001",),
                      verifiers=("TECH-001",)):
                return publication_approval_valid(
                    sample, state, contributors, verifiers
                )

            assert not valid()
            print("[PASS] Missing approval denied")

            snapshot = initialize(
                sample, object_uid(sample), hash_a, "ANA-001"
            )

            print("[PASS] Native scientific ledger initialized")

            approval = approve(
                sample,
                snapshot,
                actor_id="LAB-001",
                capabilities=("approve_final",),
                authenticated=True,
                native_allowed=True,
                scope_allowed=True,
                state_allowed=True,
                contributors=("ANA-001",),
                technical_verifiers=("TECH-001",),
            )

            assert approval is not None
            assert current_approval(sample) == approval

            print("[PASS] Scientific approval recorded")

            assert valid()
            print("[PASS] Current approval accepted")

            requirement_field = analysis.getField(
                "NumberOfRequiredVerifications"
            )

            original_requirement = requirement_field.get(analysis)
            effective_requirement = analysis.getNumberOfRequiredVerifications()

            requirement_field.set(
                analysis, effective_requirement + 1
            )

            assert analysis_graph_fingerprint(analyses) != hash_a
            assert not valid()

            print("[PASS] Changed verification requirement denied")

            requirement_field.set(
                analysis, original_requirement
            )

            assert analysis_graph_fingerprint(analyses) == hash_a

            print("[PASS] Original verification requirement restored")


            assert not valid(state="to_be_verified")
            print("[PASS] Invalid workflow state denied")

            assert not valid(contributors=("OTHER",))
            assert not valid(verifiers=("OTHER",))
            print("[PASS] Invalid provenance denied")

            field.set(analysis, "0.0266666666666668")

            hash_b = analysis_graph_fingerprint(analyses)

            assert hash_a != hash_b

            assert current_approval(sample) == approval
            assert not valid()
            print("[PASS] Untracked scientific change denied")

            advance_revision(
                sample, snapshot, hash_b, "ANA-002"
            )

            assert current_approval(sample) is None

            print("[PASS] Obsolete approval invalidated")

            assert not valid()
            print("[PASS] Obsolete approval denied")

            checkpoint.rollback()

            assert original == analysis_graph_fingerprint(analyses)

            print("[PASS] Original scientific data restored")

            tested = True
            break

        if tested:
            break

    assert tested

    print("NATIVE PUBLICATION VALIDATION : OK")

finally:
    transaction.abort()
    setSite(None)
    app.REQUEST.close()

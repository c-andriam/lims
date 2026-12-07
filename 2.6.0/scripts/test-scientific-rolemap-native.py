# -*- coding: utf-8 -*-

import transaction
import uuid

from AccessControl import getSecurityManager
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from plone import api as ploneapi
from bika.lims import api

from senaite.trimeta.samplefields.security.permissions import (
    VERIFY_TECHNICAL,
    APPROVE_FINAL,
    PUBLISH_COA,
)

app = makerequest(app)
site = app["senaite"]

admin = app.acl_users.getUserById("admin")
assert admin is not None

admin = admin.__of__(app.acl_users)

newSecurityManager(None, admin)
setSite(site)

permissions = (
    VERIFY_TECHNICAL,
    APPROVE_FINAL,
    PUBLISH_COA,
)

cases = (
    ("LabClerk", (False, False, False)),
    ("Analyst", (False, False, False)),
    ("Verifier", (True, False, False)),
    ("LabManager", (False, True, False)),
    ("Publisher", (False, False, True)),
    ("RegulatoryInspector", (False, False, False)),
    ("Client", (False, False, False)),
)

try:
    profile = "senaite.trimeta.samplefields:default"
    tool = site.portal_setup

    before = tool.getLastVersionForProfile(profile)

    print("Profile before upgrade: %r" % (before,))

    assert before != "unknown"
    assert len(before) == 1
    assert int(before[0]) <= 1015

    tool.upgradeProfile(profile)

    after = tool.getLastVersionForProfile(profile)

    assert after == ("1016",), after

    print("[PASS] Profile upgraded to 1016")

    tool.upgradeProfile(profile)

    assert tool.getLastVersionForProfile(profile) == ("1016",)

    print("[PASS] Repeated upgrade preserves profile version")

    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest"
    )

    assert brains, "No qualification sample"

    sample = api.get_object(brains[0])

    analyses = [
        api.get_object(item)
        for item in sample.getAnalyses()
    ]

    assert analyses, "No qualification analyses"

    objects = (
        ("site", site),
        ("sample", sample),
        ("analysis", analyses[0]),
    )

    for role, expected in cases:

        newSecurityManager(None, admin)

        username = "trimeta-test-" + uuid.uuid4().hex

        user = ploneapi.user.create(
            email=username + "@example.invalid",
            username=username,
            password=uuid.uuid4().hex,
            roles=(role,),
        )

        principal = site.acl_users.getUserById(username)
        assert principal is not None

        newSecurityManager(
            None, principal.__of__(site.acl_users)
        )

        assert getSecurityManager().getUser().getId() == username

        manager = getSecurityManager()

        for name, obj in objects:

            actual = tuple(
                bool(manager.checkPermission(perm, obj))
                for perm in permissions
            )

            assert actual == expected, (
                role, name, expected, actual
            )

            print("[PASS] %s | %s" % (role, name))

    from senaite.trimeta.samplefields.security.native import (
        read_native_facts,
    )
    from senaite.trimeta.samplefields.security.policy import (
        authorize,
    )

    newSecurityManager(None, admin)

    username = "trimeta-multi-" + uuid.uuid4().hex

    ploneapi.user.create(
        email=username + "@example.invalid",
        username=username,
        password=uuid.uuid4().hex,
        roles=("Analyst", "Verifier", "LabManager", "Publisher"),
    )

    principal = site.acl_users.getUserById(username)
    assert principal is not None

    newSecurityManager(
        None, principal.__of__(site.acl_users)
    )

    manager = getSecurityManager()

    assert all(
        manager.checkPermission(perm, sample)
        for perm in permissions
    )

    print("[PASS] Multiple roles resolved")

    cases = (
        ("technical_verify", "verify", analyses[0],
         "verify_technical"),
        ("final_approve", None, sample,
         "approve_final"),
        ("publish", "publish", sample,
         "publish_coa"),
    )

    for action, transition, obj, capability in cases:
        facts = read_native_facts(
            manager, obj, action, transition
        )

        assert facts["actor_id"] == username
        assert facts["authenticated"] is True
        assert facts["capabilities"] == (capability,)

    print("[PASS] Native identity and capabilities resolved")

    facts = read_native_facts(
        manager, analyses[0], "technical_verify", "verify"
    )

    facts.update(
        scope_allowed=True,
        state_allowed=True,
        contributors=(username,),
    )

    assert authorize(action="technical_verify", **facts) is False

    print("[PASS] Self-verification denied")

    facts = read_native_facts(
        manager, sample, "final_approve", None
    )

    facts.update(
        scope_allowed=True,
        state_allowed=True,
        contributors=(username,),
        technical_verifiers=("TECH-001",),
    )

    assert authorize(action="final_approve", **facts) is False

    print("[PASS] Self-approval denied")

    facts["contributors"] = ("ANA-001",)
    facts["technical_verifiers"] = (username,)

    assert authorize(action="final_approve", **facts) is False

    print("[PASS] Technical verifier cannot approve own verification")

    facts = read_native_facts(
        manager, sample, "publish", "publish"
    )

    facts.update(
        scope_allowed=True,
        state_allowed=True,
        approval_valid=False,
    )

    assert authorize(action="publish", **facts) is False

    print("[PASS] Publication without approval denied")

    print("NATIVE ROLEMAP : OK")

finally:
    newSecurityManager(None, admin)
    transaction.abort()
    setSite(None)
    app.REQUEST.close()

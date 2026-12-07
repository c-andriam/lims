# -*- coding: utf-8 -*-

import uuid
import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from plone import api as ploneapi
from bika.lims import api

from senaite.trimeta.samplefields.security.resolver import (
    resolve_context,
)
from senaite.trimeta.samplefields.security.policy import (
    authorize,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
    required_verification_counts,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    analysis_graph_fingerprint,
)
from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    approve,
    record_technical_verification,
)

app = makerequest(app)
site = app["senaite"]

admin = app.acl_users.getUserById("admin")
assert admin is not None

admin = admin.__of__(app.acl_users)

newSecurityManager(None, admin)
setSite(site)
site.setupCurrentSkin(app.REQUEST)


def create_user(roles):
    newSecurityManager(None, admin)

    username = "trimeta-test-" + uuid.uuid4().hex

    ploneapi.user.create(
        username=username,
        email=username + "@example.invalid",
        password=uuid.uuid4().hex,
        roles=roles,
    )

    principal = site.acl_users.getUserById(username)

    assert principal is not None

    return principal.__of__(site.acl_users)


def switch(user):
    newSecurityManager(None, user)


def set_state(obj, workflow_id, state):
    """Prepare a synthetic workflow state for qualification only."""

    switch(admin)

    tool = site.portal_workflow
    workflow = tool[workflow_id]

    status = dict(tool.getStatusOf(workflow_id, obj) or {})
    status["review_state"] = state

    tool.setStatusOf(workflow_id, obj, status)

    workflow.updateRoleMappingsFor(obj)

    obj.reindexObject()

    assert api.get_workflow_status_of(obj) == state


def check(label, user, context, transition, action, expected):
    switch(user)

    facts = resolve_context(context, transition, action)

    decision = authorize(action=action, **facts)

    assert decision is expected, (label, expected, facts)

    print("[PASS] " + label)

    return facts


try:
    profile = "senaite.trimeta.samplefields:default"

    site.portal_setup.upgradeProfile(profile)

    assert site.portal_setup.getLastVersionForProfile(
        profile
    ) == ("1016",)

    analyst = create_user(("Analyst", "Verifier"))
    verifier = create_user(("Verifier",))
    manager = create_user(("LabManager",))
    publisher = create_user(("Publisher",))
    secretary = create_user(("LabClerk",))

    switch(admin)

    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest",
        review_state="published",
    )

    assert brains

    sample = api.get_object(brains[0])
    analyses = resolve_sample_analyses(sample)

    assert analyses

    requirements = required_verification_counts(analyses)

    assert all(count == 1 for count in requirements.values())

    target = analyses[0]

    assert callable(getattr(target, "guard_handler", None)), (
        "Native SENAITE guard handler unavailable"
    )

    print("[PASS] Native guard handler available")


    check(
        "Missing provenance denied",
        publisher, sample, "republish", "publish", False
    )

    set_state(
        sample, "senaite_sample_workflow", "to_be_verified"
    )

    for analysis in analyses:
        set_state(
            analysis,
            "senaite_analysis_workflow",
            "to_be_verified"
        )

    switch(admin)

    fingerprint = analysis_graph_fingerprint(analyses)

    snapshot = initialize(
        sample,
        object_uid(sample),
        fingerprint,
        analyst.getId(),
    )

    check(
        "Administrator verification denied",
        admin, target, "verify", "technical_verify", False
    )

    check(
        "Secretary verification denied",
        secretary, target, "verify", "technical_verify", False
    )

    check(
        "Contributor self-verification denied",
        analyst, target, "verify", "technical_verify", False
    )

    check(
        "Authorized technical verifier accepted",
        verifier, target, "verify", "technical_verify", True
    )

    from AccessControl import Unauthorized
    from Products.CMFCore.interfaces import (
        IActionWillBeInvokedEvent,
    )
    from zope.component import getGlobalSiteManager
    from zope.interface import Interface
    from Products.DCWorkflow.interfaces import IBeforeTransitionEvent

    from senaite.trimeta.samplefields.security.events import (
        before_scientific_transition,
        before_workflow_action,
    )

    gsm = getGlobalSiteManager()

    handler_types = (Interface, IBeforeTransitionEvent)

    gsm.registerHandler(
        before_scientific_transition,
        handler_types,
    )

    try:
        switch(analyst)

        workflow = site.portal_workflow
        native_workflow = workflow["senaite_analysis_workflow"]

        assert native_workflow.isActionSupported(target, "verify"), (
            "Native guard must allow the test operation"
        )

        checkpoint = transaction.savepoint(optimistic=True)

        try:
            native_workflow.doActionFor(target, "verify")

        except Unauthorized as exc:
            assert "Trimeta: scientific transition denied" in str(exc)

        else:
            raise AssertionError("Unauthorized transition succeeded")

        assert api.get_workflow_status_of(target) == "to_be_verified"

        print("[PASS] Real unauthorized transition blocked")

        checkpoint.rollback()

        action_handler_types = (IActionWillBeInvokedEvent,)

        gsm.registerHandler(
            before_workflow_action,
            action_handler_types,
        )

        try:
            checkpoint = transaction.savepoint(optimistic=True)

            try:
                workflow.doActionFor(target, "verify")

            except Unauthorized as exc:
                assert "Trimeta: scientific transition denied" in str(exc)

            else:
                raise AssertionError(
                    "Unauthorized CMFCore transition succeeded"
                )

            assert api.get_workflow_status_of(target) == "to_be_verified"

            checkpoint.rollback()

            print("[PASS] CMFCore unauthorized transition blocked cleanly")

        finally:
            gsm.unregisterHandler(
                before_workflow_action,
                action_handler_types,
            )

        switch(verifier)

        assert native_workflow.isActionSupported(target, "verify")

        checkpoint = transaction.savepoint(optimistic=True)

        workflow.doActionFor(target, "verify")

        assert api.get_workflow_status_of(target) == "verified"

        print("[PASS] Real authorized transition completed")

        checkpoint.rollback()

        assert api.get_workflow_status_of(target) == "to_be_verified"

        print("[PASS] Real transition rolled back")

    finally:
        gsm.unregisterHandler(
            before_scientific_transition,
            handler_types,
        )

    check(
        "Premature final approval denied",
        manager, sample, None, "final_approve", False
    )

    for analysis in analyses:

        check(
            "Technical verification " + analysis.getId(),
            verifier, analysis, "verify", "technical_verify", True
        )

        record_technical_verification(
            sample,
            snapshot,
            object_uid(analysis),
            verifier.getId(),
        )

        check(
            "Repeated verification denied " + analysis.getId(),
            verifier, analysis, "verify", "technical_verify", False
        )

        set_state(
            analysis, "senaite_analysis_workflow", "verified"
        )

    set_state(
        sample, "senaite_sample_workflow", "verified"
    )

    assert analysis_graph_fingerprint(analyses) == fingerprint

    check(
        "Publication without final approval denied",
        publisher, sample, "publish", "publish", False
    )

    check(
        "Technical verifier final approval denied",
        verifier, sample, None, "final_approve", False
    )

    facts = check(
        "Authorized final approval accepted",
        manager, sample, None, "final_approve", True
    )

    approval = approve(sample, snapshot, **facts)

    assert approval is not None

    check(
        "Repeated final approval denied",
        manager, sample, None, "final_approve", False
    )

    check(
        "LabManager publication denied",
        manager, sample, "publish", "publish", False
    )

    check(
        "Publisher authorized with valid approval",
        publisher, sample, "publish", "publish", True
    )

    check(
        "Premature republication denied",
        publisher, sample, "republish", "publish", False
    )

    for analysis in analyses:
        set_state(
            analysis, "senaite_analysis_workflow", "published"
        )

    set_state(
        sample, "senaite_sample_workflow", "published"
    )

    check(
        "Authorized republication accepted",
        publisher, sample, "republish", "publish", True
    )

    switch(admin)

    field = target.getField("NumberOfRequiredVerifications")

    field.set(
        target,
        target.getNumberOfRequiredVerifications() + 1
    )

    check(
        "Changed scientific requirement denies republication",
        publisher, sample, "republish", "publish", False
    )

    print("NATIVE SCIENTIFIC RESOLVER : OK")

finally:
    switch(admin)
    transaction.abort()
    setSite(None)
    app.REQUEST.close()

# -*- coding: utf-8 -*-
"""Reopen only the disposable CI fixture after the browser transaction tests."""
import os
from decimal import Decimal

import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from bika.lims import api
from zope.component.hooks import setSite
from zope.globalrequest import setRequest
from zope.interface import alsoProvides

from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.security.guards import WorkflowGuard
from senaite.trimeta.samplefields.security.ledger import current_approval, read_ledger
from senaite.trimeta.samplefields.security.provenance import contributors_from_ledger
from senaite.trimeta.samplefields.security.resolver import resolve_context
from senaite.trimeta.samplefields.security.revision import protected_scientific_snapshot
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses
from senaite.trimeta.samplefields.security.snapshot import object_uid


def require(condition, message):
    if not condition:
        raise AssertionError(message)


require(os.environ.get("QA_READBACK") == "recette" and all(
    os.path.isfile("/data/" + marker) for marker in (".recette", ".ready", ".seeded")),
    "Dedicated fixture required")
app = makerequest(app)
site = app["senaite"]
setSite(site)
request = site.REQUEST
setRequest(request)
alsoProvides(request, ISenaiteTrimetaLayer)
try:
    admin = app.acl_users.getUserById("admin")
    require(admin is not None, "Missing fixture administrator")
    newSecurityManager(None, admin.__of__(app.acl_users))
    site.setupCurrentSkin(request)
    require(getattr(site, "_trimeta_qa_seed", False), "Synthetic marker missing")
    client = site.clients["client-1"]
    require(client.getId() == "client-1" and len(client.objectIds("AnalysisRequest")) == 2,
            "Unexpected sample fixture")
    baseline = []
    for sample_id, origin, result, count in (
            ("QAT-0001", "Recette CI A", "1.75", 2),
            ("QAT-0002", "Recette CI B", "2.50", 1)):
        sample = client[sample_id]
        analyses = resolve_sample_analyses(sample)
        require(len(analyses) == 1, "Unexpected scientific scope")
        analysis = analyses[0]
        uid = object_uid(analysis)
        worksheet = analysis.getWorksheet()
        require(sample.getField("Origin").get(sample) == origin, "Origin readback mismatch")
        stored = analysis.getField("Result").get(analysis)
        require(Decimal(str(stored).replace(",", ".")) == Decimal(result),
                "Stored result mismatch")
        require(worksheet is not None and worksheet.getId() == "WS-001"
                and api.get_workflow_status_of(worksheet) == "open"
                and api.get_workflow_status_of(analysis) == "assigned",
                "Import unexpectedly changed workflow or assignment")
        require(analysis.getAnalyst() == "qa_analyst", "Assignment changed")
        record = read_ledger(sample)
        current = protected_scientific_snapshot(sample)
        require(record["snapshot"][0] == current[0] and current[1] == (uid,)
                and record["snapshot"][2] == current[2], "Scientific fingerprint mismatch")
        require("qa_analyst" in (contributors_from_ledger(record, current[0]) or ()),
                "Scientific contributor missing")
        events = tuple(event for event in record["revisions"]
                       if event["actor_id"] == "qa_analyst" and event["reason"] == "data_change")
        require(len(events) == count, "Unexpected number of scientific writes")
        for event in events:
            require(any(item == uid and ("stored_result" in fields or "result" in fields)
                        for item, fields in event.get("changes", ())),
                    "Result change absent from revision evidence")
        require(current_approval(sample) is None and not record.get("technical_verifications"),
                "Draft import generated approval or verification")
        baseline.append((sample, record, api.get_workflow_status_of(sample)))
        print("PASS persisted result, scientific revision and assignment: " + sample_id)

    publisher = site.acl_users.getUserById("qa_publisher")
    require(publisher is not None, "Missing publisher")
    newSecurityManager(None, publisher.__of__(site.acl_users))
    for sample, record, state in baseline:
        guard = WorkflowGuard(sample, resolve_context)
        for action in ("prepublish", "publish", "republish"):
            require(not guard.guard(action), "Draft publication authorized")
        require(read_ledger(sample) == record and api.get_workflow_status_of(sample) == state,
                "Read-only guard altered sample")
    print("PASS draft publication denied for both persisted samples")

    # Exercise actual native transitions on the persisted first sample.
    # The second sample stays a draft. All mutations below are aborted.
    import json
    from AccessControl import Unauthorized, getSecurityManager
    from zExceptions import Forbidden
    from plone.protect import createToken
    from zope.component import queryMultiAdapter
    from senaite.trimeta.samplefields.browser.final_approval import approval_form
    from senaite.trimeta.samplefields.security.http import ScientificListingMixin

    sample, original, state = baseline[0]
    other, other_record, other_state = baseline[1]
    analysis = resolve_sample_analyses(sample)[0]
    worksheet = analysis.getWorksheet()
    uid = api.get_uid(analysis)

    def login(role):
        user = site.acl_users.getUserById("qa_" + role.lower())
        require(user is not None, "Missing synthetic actor")
        newSecurityManager(request, user.__of__(site.acl_users))
        active = getSecurityManager().getUser()
        roles = active.getRolesInContext(sample)
        require(active.getId() == user.getId() and role in roles
                and "Manager" not in roles and "Site Administrator" not in roles,
                "Unexpected effective identity")
        return active.getId()

    def prepare(method="POST", token=None):
        request.form.clear()
        request.other.pop("_authenticator", None)
        request.other.pop("HTTP_X_CSRF_TOKEN", None)
        request.environ.pop("HTTP_X_CSRF_TOKEN", None)
        request.environ["REQUEST_METHOD"] = method
        request.set("REQUEST_METHOD", method)
        request.environ["CONTENT_TYPE"] = "application/json"
        request.response.setStatus(200)
        if token is not None:
            request.environ["HTTP_X_CSRF_TOKEN"] = token
            request.form["_authenticator"] = token

    def transition(action, role):
        login(role)
        prepare(token=createToken())
        request.set("BODY", json.dumps({"uids": [uid], "transition": action,
                                        "chained_uids": [uid]}))
        view = queryMultiAdapter((worksheet, request), name="analyses_classic_view")
        require(isinstance(view, ScientificListingMixin), "Native scientific listing missing")
        view.publishTraverse(request, "do_action_for")
        response = json.loads(view())
        require(response.get("errors") == {}, "Native transition returned errors")

    def capture():
        return (read_ledger(sample), api.get_workflow_status_of(sample),
                api.get_workflow_status_of(analysis), analysis.getResult(),
                protected_scientific_snapshot(sample))

    def foreign_unchanged():
        require(read_ledger(other) == other_record
                and api.get_workflow_status_of(other) == other_state
                and api.get_workflow_status_of(resolve_sample_analyses(other)[0]) == "assigned",
                "Unrelated draft modified")

    def deny(callback):
        before = capture()
        try:
            callback()
        except (Unauthorized, Forbidden):
            pass
        else:
            raise AssertionError("Unauthorized operation accepted")
        require(capture() == before, "Denied operation modified scientific evidence")
        foreign_unchanged()

    transition("submit", "Analyst")
    require(api.get_workflow_status_of(analysis) == "to_be_verified",
            "Native submission did not transition")
    require(read_ledger(sample)["snapshot"] == original["snapshot"],
            "Submission changed scientific revision")
    login("Analyst")
    require(not WorkflowGuard(analysis, resolve_context).guard("verify"),
            "Contributor allowed to verify own measurement")
    require(approval_form(sample) is None, "Contributor allowed to approve")
    foreign_unchanged()

    transition("verify", "Verifier")
    require(api.get_workflow_status_of(analysis) == "verified"
            and api.get_workflow_status_of(sample) == "verified", "Native verification failed")
    verified = read_ledger(sample)
    require(verified["snapshot"] == original["snapshot"]
            and protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
            "Verification modified measurement or fingerprint")
    events = verified.get("technical_verifications", ())
    require(len(events) == 1 and events[0]["actor_id"] == "qa_verifier"
            and events[0]["analysis_uid"] == uid and events[0]["snapshot"] == original["snapshot"],
            "Verification evidence mismatch")
    foreign_unchanged()
    print("PASS native submission and independent technical verification")

    login("Publisher")
    deny(lambda: site.portal_workflow.doActionFor(sample, "publish"))
    login("Verifier")
    require(approval_form(sample) is None, "Verifier can approve")
    login("LabManager")
    decision = approval_form(sample)
    require(decision is not None, "Independent lab manager cannot approve")
    require(decision["fingerprint"] == original["snapshot"][2], "Approval form fingerprint mismatch")

    def approval_request(method="POST", token=None, revision=None):
        prepare(method, token)
        for key in ("uid", "revision", "fingerprint"):
            request.form[key] = decision[key]
        if revision is not None:
            request.form["revision"] = revision
        view = queryMultiAdapter((sample, request), name="trimeta-final-approval")
        require(view is not None, "Approval view missing")
        return view()

    login("Verifier")
    deny(lambda: approval_request(token=createToken()))
    login("LabManager")
    deny(lambda: approval_request(method="GET", token=createToken()))
    deny(lambda: approval_request())
    deny(lambda: approval_request(token=decision["token"], revision="0"))
    require(current_approval(sample) is None, "Denied approval persisted")
    approval_request(token=decision["token"])
    approved = current_approval(sample)
    require(approved and approved["actor_id"] == "qa_labmanager"
            and approved["snapshot"] == original["snapshot"]
            and approved["technical_verifiers"] == ("qa_verifier",)
            and "qa_analyst" in approved["contributors"],
            "Final approval evidence mismatch")
    require(api.get_workflow_status_of(sample) == "verified", "Approval published the sample")
    deny(lambda: approval_request(token=decision["token"]))
    print("PASS version-bound independent final approval, CSRF and stale request denial")

    login("Publisher")
    for action in ("publish", "republish"):
        require(WorkflowGuard(sample, resolve_context).guard(action),
                "Approved revision not publishable")
        point = transaction.savepoint(optimistic=True)
        try:
            # Deliberate scientific drift only in the disposable transaction.
            analysis.getField("Result").set(analysis, "99.7")
            require(not WorkflowGuard(sample, resolve_context).guard(action),
                    "Changed fingerprint still publishable")
            deny(lambda: site.portal_workflow.doActionFor(sample, action))
        finally:
            point.rollback()
        require(protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
                "Synthetic drift rollback failed")
        site.portal_workflow.doActionFor(sample, action)
        require(api.get_workflow_status_of(sample) == "published"
                and current_approval(sample) == approved
                and protected_scientific_snapshot(sample)[2] == original["snapshot"][2],
                "Native publication altered approved evidence")
        foreign_unchanged()
        print("PASS native " + action + " and denial of scientific drift")
    print("PASS complete scientific role separation; qualification changes will be aborted")
finally:
    transaction.abort()
    setRequest(None)
    setSite(None)
    app.REQUEST.close()

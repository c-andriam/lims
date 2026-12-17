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
finally:
    transaction.abort()
    setRequest(None)
    setSite(None)
    app.REQUEST.close()

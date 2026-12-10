# -*- coding: utf-8 -*-

import json
import transaction

from decimal import Decimal

from Testing.makerequest import makerequest
from zope.component.hooks import setSite
from zope.globalrequest import setRequest

from AccessControl.SecurityManagement import newSecurityManager

from bika.lims import api

from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
    get_metadata_locks,
)

from senaite.trimeta.samplefields.security.revision import (
    protected_scientific_snapshot,
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


try:

    with open("/tmp/d16-http-fixture.json") as f:
        fixture = json.load(f)

    app = makerequest(app)
    site = app["d16-qualification"]

    request = site.REQUEST

    setSite(site)
    setRequest(request)

    admin = app.acl_users.getUserById("d16_admin")

    require(admin is not None, "Qualification admin missing")

    newSecurityManager(
        request,
        admin.__of__(app.acl_users),
    )

    a = api.get_object_by_uid(fixture["uid_a"])
    b = api.get_object_by_uid(fixture["uid_b"])

    require(a is not None, "Analysis A missing")
    require(b is not None, "Analysis B missing")

    sample_a = a.getRequest()
    sample_b = b.getRequest()

    ledger_a = read_ledger(sample_a)
    ledger_b = read_ledger(sample_b)

    expected = "12.5"

    if str(fixture["result_a"]) == expected:
        expected = "13.5"

    print("===== PERSISTENT SCIENTIFIC RESULT =====")

    require(
        Decimal(str(a.getResult())) == Decimal(expected),
        "HTTP result not persisted",
    )

    print("[PASS] Persistent result: {}".format(a.getResult()))

    print("===== SCIENTIFIC REVISION =====")

    require(
        ledger_a["snapshot"][1]
        == fixture["revision_a"] + 1,
        "Unexpected scientific revision count",
    )

    print("[PASS] Exactly one persistent scientific revision")
    print("[PASS] HTTP autosave idempotence")

    print("===== SCIENTIFIC FINGERPRINTS =====")

    for sample, ledger in (
        (sample_a, ledger_a),
        (sample_b, ledger_b),
    ):

        require(
            ledger["snapshot"][2]
            == protected_scientific_snapshot(sample)[2],
            "Scientific fingerprint mismatch",
        )

    print("[PASS] Both scientific fingerprints consistent")

    print("===== PERSISTENT METADATA LOCK =====")

    require(
        fixture["uid_a"] in get_metadata_locks(ledger_a),
        "Persistent metadata lock missing",
    )

    print("[PASS] Result metadata lock persisted")

    print("===== FOREIGN SAMPLE ISOLATION =====")

    require(
        a.getRequest().UID() != b.getRequest().UID(),
        "Expected two distinct samples",
    )

    require(
        b.getResult() == fixture["result_b"],
        "Foreign result modified",
    )

    require(
        ledger_b["snapshot"][1] == fixture["revision_b"],
        "Foreign revision modified",
    )

    print("[PASS] Foreign sample result preserved")
    print("[PASS] Foreign sample revision preserved")


    from bika.lims.interfaces import ISubmitted

    print("===== PERSISTENT SUBMISSION STATE =====")

    require(
        api.get_workflow_status_of(a) == "to_be_verified",
        "HTTP submission state not persisted",
    )

    require(
        ISubmitted.providedBy(a),
        "Native submitted marker missing",
    )

    require(
        api.get_workflow_status_of(b) == "assigned",
        "Foreign analysis workflow modified",
    )

    require(
        not ISubmitted.providedBy(b),
        "Foreign analysis submitted unexpectedly",
    )

    print("[PASS] Native submission persisted")
    print("[PASS] Submitted marker persisted")
    print("[PASS] Foreign workflow state preserved")
    print("[PASS] No additional scientific revision")

    print("===== FINAL EVIDENCE =====")

    print("Sample A: {}".format(sample_a.getId()))
    print("Result A: {}".format(a.getResult()))
    print("Revision A: {}".format(ledger_a["snapshot"][1]))

    print("Sample B: {}".format(sample_b.getId()))
    print("Result B: {!r}".format(b.getResult()))
    print("Revision B: {}".format(ledger_b["snapshot"][1]))

    print("[PASS] Independent HTTP persistence qualified")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

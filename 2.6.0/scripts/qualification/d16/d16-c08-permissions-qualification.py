import json
import transaction

from DateTime import DateTime
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest

from zope.component import queryMultiAdapter
from zope.component.hooks import setSite
from zope.interface import alsoProvides
from zope.globalrequest import setRequest

from bika.lims import api

from senaite.trimeta.samplefields.interfaces import (
    ISenaiteTrimetaLayer,
)
from senaite.trimeta.samplefields.browser.sample_add import (
    SampleAddView,
)
from senaite.trimeta.samplefields.browser.sample_submit import (
    TrimetaSampleSubmitView,
)
from senaite.trimeta.samplefields.security.ledger import read_ledger
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def catalog_uids(catalog, portal_type):
    return sorted(
        brain.UID
        for brain in catalog.unrestrictedSearchResults(
            portal_type=portal_type
        )
    )


try:
    if getattr(app, "REQUEST", None) is None:
        app = makerequest(app)

    site = app["d16-qualification"]
    setSite(site)

    request = site.REQUEST
    setRequest(request)
    alsoProvides(request, ISenaiteTrimetaLayer)

    admin = app.acl_users.getUserById("d16_admin")

    require(admin is not None, "Missing qualification user")

    newSecurityManager(
        None,
        admin.__of__(app.acl_users),
    )

    with open("/tmp/d16-native-evidence.json") as stream:
        evidence = json.load(stream)

    primary_uid = evidence[0]["sample_uid"]
    primary = api.get_object_by_uid(primary_uid)

    require(primary is not None, "Primary sample missing")

    client = primary.getClient()

    service_uid = resolve_sample_analyses(primary)[0].getServiceUID()

    view = queryMultiAdapter(
        (site, request),
        name="ajax_ar_add",
    )

    require(
        isinstance(view, TrimetaSampleSubmitView),
        "Incorrect Trimeta view",
    )

    native_class = SampleAddView.__mro__[1]

    print("Native view: {}".format(native_class))

    def baseline():
        return {
            "samples": catalog_uids(
                site.senaite_catalog_sample,
                "AnalysisRequest",
            ),
            "analyses": catalog_uids(
                site.senaite_catalog_analysis,
                "Analysis",
            ),
            "children": sorted(client.objectIds()),
            "ledger": read_ledger(primary),
        }

    initial = baseline()

    require(len(initial["samples"]) == 2, "Invalid sample baseline")
    require(len(initial["analyses"]) == 2, "Invalid analysis baseline")

    def make_record(field=None):
        record = {
            "Client": api.get_uid(client),
            "SampleType": api.get_uid(primary.getSampleType()),
            "SamplingDate": DateTime(),
            "Analyses": [service_uid],
            "NumSamples": 1,
        }

        if field:
            record[field] = primary_uid

        return record

    def verify_relation(sample, accessor):
        related = getattr(sample, accessor)()

        require(
            related is not None,
            "Expected relation missing",
        )

        require(
            api.get_uid(related) == primary_uid,
            "Incorrect sample relation",
        )



    import uuid

    from AccessControl import Unauthorized
    from AccessControl import getSecurityManager
    from AccessControl.SecurityManagement import (
        newSecurityManager,
        setSecurityManager,
    )

    from bika.lims.interfaces import (
        ISubmitted,
        IWorkflowActionAdapter,
    )

    from bika.lims.utils.analysisrequest import receive_sample

    from zope.component import queryMultiAdapter

    from senaite.core.permissions import (
        EditResults,
        FieldEditAnalysisResult,
        FieldEditAnalysisRemarks,
    )

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)

    admin_manager = getSecurityManager()

    receive_sample(primary)

    analysis = resolve_sample_analyses(primary)[0]
    uid = api.get_uid(analysis)

    print("===== CREATE REAL QUALIFICATION USERS =====")

    users = {}

    for role in ("Analyst", "LabClerk", "Verifier"):

        user_id = "d16_{}_{}".format(
            role.lower(),
            uuid.uuid4().hex[:10],
        )

        site.portal_membership.addMember(
            user_id,
            uuid.uuid4().hex,
            [role],
            [],
        )

        user = site.acl_users.getUserById(user_id)

        require(
            user is not None,
            "Qualification user not created",
        )

        users[role] = user.__of__(site.acl_users)

        print("[PASS] Created temporary role: {}".format(role))

    analyst_id = users["Analyst"].getId()

    # Assign the real analyst as part of the test fixture.
    analysis.setAnalyst(analyst_id)

    require(
        analysis.getAnalyst() == analyst_id,
        "Native analyst assignment failed",
    )

    adapter = queryMultiAdapter(
        (primary, request),
        interface=IWorkflowActionAdapter,
        name="workflow_action_submit",
    )

    require(
        isinstance(adapter, TrimetaSubmitAdapter),
        "Incorrect submission adapter",
    )

    def capture():

        return {
            "result": analysis.getResult(),
            "remarks": analysis.getRemarks(),
            "ledger": read_ledger(primary),
            "analysis_state":
                api.get_workflow_status_of(analysis),
            "sample_state":
                api.get_workflow_status_of(primary),
            "submitted": ISubmitted.providedBy(analysis),
            "fingerprint":
                protected_scientific_snapshot(primary)[2],
        }

    def login(role):

        newSecurityManager(request, users[role])

        manager = getSecurityManager()

        require(
            manager.getUser().getId()
            == users[role].getId(),
            "Incorrect effective identity",
        )

        roles = manager.getUser().getRolesInContext(
            analysis
        )

        require(role in roles, "Missing effective role")

        require(
            "Manager" not in roles
            and "Site Administrator" not in roles,
            "Unexpected administrative privilege",
        )

        print("Effective role: {}".format(role))

        print("Effective roles: {}".format(
            sorted(roles)
        ))

        print("EditResults: {}".format(
            bool(manager.checkPermission(
                EditResults, analysis
            ))
        ))

        print("FieldEditAnalysisResult: {}".format(
            bool(manager.checkPermission(
                FieldEditAnalysisResult, analysis
            ))
        ))

        return manager

    initial = capture()

    require(
        initial["ledger"]["snapshot"][2]
        == initial["fingerprint"],
        "Invalid initial scientific evidence",
    )

    print("===== A: LABCLERK SUBMISSION DENIED =====")

    print("===== B: VERIFIER SUBMISSION DENIED =====")

    for role in ("LabClerk", "Verifier"):

        manager = login(role)

        require(
            not manager.checkPermission(
                EditResults, analysis
            ),
            "Unexpected result editing permission",
        )

        request.form["Result"] = {
            uid: "99.99",
        }

        try:

            try:
                adapter._submit([analysis])

            except Unauthorized:
                print("[PASS] {} submission denied".format(
                    role
                ))

            else:
                raise RuntimeError(
                    "Unauthorized submission accepted"
                )

        finally:
            setSecurityManager(admin_manager)

        require(
            capture() == initial,
            "Denied submission changed scientific data",
        )

        print("[PASS] Scientific data preserved")

    print("===== C: INDIVIDUAL FIELD PERMISSION =====")

    checkpoint = transaction.savepoint(optimistic=True)

    try:

        # Restrict remarks temporarily, without removing
        # the normal permission to enter results.
        analysis.manage_permission(
            FieldEditAnalysisRemarks,
            roles=["Manager"],
            acquire=0,
        )

        manager = login("Analyst")

        require(
            manager.checkPermission(
                EditResults, analysis
            ),
            "Analyst lacks native result permission",
        )

        require(
            manager.checkPermission(
                FieldEditAnalysisResult, analysis
            ),
            "Analyst lacks field result permission",
        )

        require(
            not manager.checkPermission(
                FieldEditAnalysisRemarks, analysis
            ),
            "Remarks restriction not effective",
        )

        request.form["Result"] = {
            uid: "12.34",
        }

        request.form["Remarks"] = {
            uid: "Forbidden modification",
        }

        try:
            adapter._submit([analysis])

        except Unauthorized:
            print("[PASS] Forbidden field rejected")

        else:
            raise RuntimeError(
                "Forbidden field modification accepted"
            )

    finally:
        setSecurityManager(admin_manager)
        checkpoint.rollback()

    require(
        capture() == initial,
        "Field rejection did not preserve scientific data",
    )

    print("[PASS] No partial scientific write")

    print("===== D: REAL ANALYST SUBMISSION =====")

    manager = login("Analyst")

    require(
        manager.checkPermission(
            EditResults, analysis
        ),
        "Analyst result editing not permitted",
    )

    request.form.pop("Remarks", None)

    request.form["Result"] = {
        uid: "12.34",
    }

    try:

        submitted = adapter._submit([analysis])

        require(
            len(submitted) == 1,
            "Analyst submission incomplete",
        )

    finally:
        setSecurityManager(admin_manager)

    current = capture()

    require(
        current["result"] == "12.34",
        "Incorrect scientific result",
    )

    require(
        current["analysis_state"] == "to_be_verified",
        "Incorrect analysis workflow state",
    )

    require(
        current["submitted"],
        "Native submitted marker missing",
    )

    require(
        current["ledger"]["snapshot"][1]
        == initial["ledger"]["snapshot"][1] + 1,
        "Incorrect scientific revision",
    )

    require(
        current["ledger"]["snapshot"][2]
        == current["fingerprint"],
        "Scientific fingerprint mismatch",
    )

    require(
        current["ledger"]["revisions"][-1]["actor_id"]
        == analyst_id,
        "Incorrect scientific contributor",
    )

    require(
        analysis.getSubmittedBy() == analyst_id,
        "Native workflow actor mismatch",
    )

    require(
        current["ledger"]["revisions"][:-1]
        == initial["ledger"]["revisions"],
        "Previous scientific history modified",
    )

    print("[PASS] Real Analyst submission succeeded")
    print("[PASS] Native workflow actor correct")
    print("[PASS] Scientific contributor correct")
    print("[PASS] Previous history preserved")
    print("[PASS] Scientific permissions qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All temporary users and test data aborted")

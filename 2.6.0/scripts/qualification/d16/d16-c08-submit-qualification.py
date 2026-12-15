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



    from bika.lims.interfaces import (
        IWorkflowActionAdapter,
        ISubmitted,
    )

    from bika.lims.utils.analysisrequest import receive_sample

    from zope.component import queryMultiAdapter

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)

    receive_sample(primary)

    analysis = resolve_sample_analyses(primary)[0]

    uid = api.get_uid(analysis)

    initial = read_ledger(primary)

    original_result = analysis.getResult()

    initial_state = api.get_workflow_status_of(analysis)

    sample_state = api.get_workflow_status_of(primary)

    baseline = transaction.savepoint(optimistic=True)

    print("===== A: ADAPTER RESOLUTION =====")

    adapter = queryMultiAdapter(
        (primary, request),
        interface=IWorkflowActionAdapter,
        name="workflow_action_submit",
    )

    require(
        isinstance(adapter, TrimetaSubmitAdapter),
        "Trimeta submission adapter not selected",
    )

    print("[PASS] Trimeta submission adapter selected")

    print("===== B: NATIVE SCIENTIFIC SUBMISSION =====")

    request.form["Result"] = {
        uid: "12.34",
    }

    submitted = adapter._submit([analysis])

    require(
        len(submitted) == 1,
        "Incorrect submitted analysis count",
    )

    require(
        analysis.getResult() == "12.34",
        "Scientific result not saved",
    )

    require(
        api.get_workflow_status_of(analysis)
        == "to_be_verified",
        "Incorrect submitted analysis state",
    )

    require(
        ISubmitted.providedBy(analysis),
        "Missing native submitted marker",
    )

    current = read_ledger(primary)

    require(
        current["snapshot"][1] == 2,
        "Scientific revision not advanced",
    )

    require(
        current["snapshot"][2] ==
        protected_scientific_snapshot(primary)[2],
        "Scientific fingerprint mismatch",
    )

    require(
        current["revisions"][-1]["actor_id"] ==
        "d16_admin",
        "Incorrect scientific contributor",
    )

    print("Result: {}".format(analysis.getResult()))
    print("Analysis state: {}".format(
        api.get_workflow_status_of(analysis)
    ))
    print("Sample state: {}".format(
        api.get_workflow_status_of(primary)
    ))

    print("[PASS] Native submission succeeded")
    print("[PASS] Scientific revision preserved")
    print("[PASS] Scientific fingerprint current")

    print("===== C: SUBMITTED RESULT EDIT CONTROL =====")

    request.form["Result"] = {
        uid: "99.99",
    }

    from AccessControl import Unauthorized

    try:
        adapter._submit([analysis])

    except Unauthorized:
        print("[PASS] Submitted result editing refused")

    else:
        raise RuntimeError("Submitted result modified")

    require(
        analysis.getResult() == "12.34",
        "Submitted result changed",
    )

    require(
        read_ledger(primary) == current,
        "Submitted scientific ledger changed",
    )

    baseline.rollback()

    baseline = transaction.savepoint(optimistic=True)

    print("===== D: LATE WORKFLOW FAILURE =====")

    request.form["Result"] = {
        uid: "56.78",
    }

    original_do_action = adapter.do_action

    def failing_action(action, objects):

        # Execute the actual native transition first.
        transitioned = original_do_action(
            action, objects
        )

        require(
            len(transitioned) == 1,
            "Native transition did not execute",
        )

        # Simulate failure after the native transition.
        return []

    adapter.do_action = failing_action

    try:

        try:
            adapter._submit([analysis])

        except ValueError as exc:

            require(
                str(exc) ==
                "Native scientific submission failed",
                "Unexpected scientific submission error",
            )

        else:
            raise RuntimeError("Late failure not detected")

    finally:
        adapter.do_action = original_do_action

    require(
        analysis.getResult() == original_result,
        "Scientific result not rolled back",
    )

    require(
        read_ledger(primary) == initial,
        "Scientific ledger not rolled back",
    )

    require(
        api.get_workflow_status_of(analysis) ==
        initial_state,
        "Analysis workflow not rolled back",
    )

    require(
        api.get_workflow_status_of(primary) ==
        sample_state,
        "Sample workflow not rolled back",
    )

    require(
        not ISubmitted.providedBy(analysis),
        "Native submitted marker not rolled back",
    )

    print("[PASS] Result rolled back")
    print("[PASS] Scientific ledger rolled back")
    print("[PASS] Analysis workflow rolled back")
    print("[PASS] Sample workflow rolled back")

    print("===== E: UNTRACKED RESULT CONTROL =====")

    analysis.setResult("88.88")

    request.form["Result"] = {
        uid: "77.77",
    }

    try:
        adapter._submit([analysis])

    except ValueError as exc:

        require(
            str(exc) == "Untracked scientific modification",
            "Unexpected stale scientific evidence error",
        )

    else:
        raise RuntimeError("Stale evidence accepted")

    require(
        analysis.getResult() == "88.88",
        "Untracked result unexpectedly overwritten",
    )

    require(
        read_ledger(primary) == initial,
        "Untracked mutation attributed retrospectively",
    )

    print("[PASS] Untracked scientific evidence refused")

    baseline.rollback()

    require(
        read_ledger(primary) == initial,
        "Original scientific history not restored",
    )

    require(
        analysis.getResult() == original_result,
        "Original scientific result not restored",
    )

    print("[PASS] C08.2 sample submission qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C08.2 qualification transaction aborted")

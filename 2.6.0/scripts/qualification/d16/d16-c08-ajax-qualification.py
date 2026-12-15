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



    from AccessControl import Unauthorized
    from Acquisition import aq_base

    from bika.lims.interfaces import (
        IWorksheetFolder,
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

    print("===== PREPARE NATIVE WORKSHEET FIXTURE =====")

    samples = sorted(
        [
            item for item in client.objectValues()
            if item.portal_type == "AnalysisRequest"
        ],
        key=lambda item: item.getId(),
    )

    require(len(samples) == 2, "Unexpected sample count")

    for sample in samples:
        receive_sample(sample)

    analyses = [
        resolve_sample_analyses(sample)[0]
        for sample in samples
    ]

    a, b = analyses

    initial_ledgers = tuple(
        read_ledger(sample)
        for sample in samples
    )

    folders = [
        item for item in site.objectValues()
        if IWorksheetFolder.providedBy(item)
    ]

    require(
        len(folders) == 1,
        "Worksheet folder not uniquely resolved",
    )

    worksheet = api.create(folders[0], "Worksheet")

    request["ws_uid"] = api.get_uid(worksheet)

    worksheet.addAnalyses(analyses)

    for analysis in analyses:

        require(
            analysis.getWorksheet() is not None,
            "Native worksheet assignment missing",
        )

        require(
            aq_base(analysis.getWorksheet())
            is aq_base(worksheet),
            "Incorrect worksheet assignment",
        )

        require(
            api.get_workflow_status_of(analysis) == "assigned",
            "Analysis not assigned",
        )

    print("Worksheet: {}".format(worksheet.getId()))

    for analysis in analyses:
        print("Assigned analysis: {}".format(
            api.get_uid(analysis)
        ))

    require(
        tuple(read_ledger(sample) for sample in samples)
        == initial_ledgers,
        "Assignment modified scientific history",
    )

    print("[PASS] Native worksheet fixture created")
    print("[PASS] Two distinct samples assigned")


    from senaite.app.listing.ajax import AjaxListingView
    from senaite.core.interfaces import IDataManager
    from zope.component import queryAdapter

    from senaite.trimeta.samplefields.security.ajax import (
        apply_ajax_save_queue,
    )

    view = AjaxListingView(worksheet, request)

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)

    for analysis in analyses:

        manager = queryAdapter(
            analysis,
            interface=IDataManager,
        )

        require(
            manager is not None,
            "Native data manager missing",
        )

        print("Native data manager: {}".format(
            type(manager).__name__
        ))

    def capture():

        return {
            "results": tuple(
                item.getResult()
                for item in analyses
            ),
            "ledgers": tuple(
                read_ledger(item)
                for item in samples
            ),
            "fingerprints": tuple(
                protected_scientific_snapshot(item)[2]
                for item in samples
            ),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in analyses
            ),
            "sample_states": tuple(
                api.get_workflow_status_of(item)
                for item in samples
            ),
            "submitted": tuple(
                ISubmitted.providedBy(item)
                for item in analyses
            ),
            "worksheet_state":
                api.get_workflow_status_of(worksheet),
        }

    initial = capture()

    baseline = transaction.savepoint(optimistic=True)

    print("===== A: NATIVE AJAX BATCH SAVE =====")

    queue = {
        uid_a: {"Result": "12.34"},
        uid_b: {"Result": "56.78"},
    }

    updated, snapshots = apply_ajax_save_queue(
        view,
        queue,
    )

    require(
        set(api.get_uid(item) for item in updated)
        == set((uid_a, uid_b)),
        "Unexpected updated objects",
    )

    current = capture()

    require(
        current["results"] == ("12.34", "56.78"),
        "Incorrect native AJAX results",
    )

    for previous, record, fingerprint in zip(
        initial["ledgers"],
        current["ledgers"],
        current["fingerprints"],
    ):

        require(
            record["snapshot"][1]
            == previous["snapshot"][1] + 1,
            "Scientific revision missing",
        )

        require(
            record["snapshot"][2] == fingerprint,
            "Scientific fingerprint mismatch",
        )

        require(
            record["revisions"][:-1]
            == previous["revisions"],
            "Previous history modified",
        )

        require(
            record["revisions"][-1]["actor_id"]
            == "d16_admin",
            "Incorrect contributor",
        )

    for key in (
        "states",
        "sample_states",
        "submitted",
        "worksheet_state",
    ):

        require(
            current[key] == initial[key],
            "AJAX save changed workflow: {}".format(key),
        )

    print("[PASS] Native AJAX results saved")
    print("[PASS] Both scientific revisions advanced")
    print("[PASS] Both scientific fingerprints current")
    print("[PASS] Workflow states preserved")

    print("===== B: IDENTICAL AJAX SAVE =====")

    apply_ajax_save_queue(view, queue)

    require(
        capture() == current,
        "Identical values changed scientific history",
    )

    print("[PASS] Identical AJAX save is idempotent")

    print("===== C: INVALID SECOND FIELD =====")

    invalid_queue = {
        uid_a: {"Result": "99.99"},
        uid_b: {"InvalidScientificField": "88.88"},
    }

    try:

        apply_ajax_save_queue(view, invalid_queue)

    except ValueError as exc:

        require(
            str(exc).startswith(
                "Unqualified scientific field"
            ),
            "Unexpected invalid field error",
        )

    else:
        raise RuntimeError("Invalid field accepted")

    require(
        capture() == current,
        "Invalid field changed batch data",
    )

    print("[PASS] Entire invalid queue refused")

    print("===== D: LATE NATIVE NOTIFICATION FAILURE =====")

    original_notify = view.notify_edited

    notifications = []

    def failing_notify(obj):

        original_notify(obj)

        notifications.append(api.get_uid(obj))

        if len(notifications) == 2:
            raise RuntimeError(
                "Injected AJAX notification failure"
            )

    view.notify_edited = failing_notify

    try:

        try:

            apply_ajax_save_queue(
                view,
                {
                    uid_a: {"Result": "99.99"},
                    uid_b: {"Result": "88.88"},
                },
            )

        except RuntimeError as exc:

            require(
                str(exc)
                == "Injected AJAX notification failure",
                "Unexpected AJAX exception",
            )

        else:
            raise RuntimeError(
                "Expected AJAX failure missing"
            )

    finally:
        view.notify_edited = original_notify

    require(
        len(notifications) == 2,
        "Native notifications were not executed",
    )

    require(
        capture() == current,
        "Late AJAX failure not rolled back",
    )

    print("[PASS] Native notifications executed")
    print("[PASS] Both AJAX writes rolled back")
    print("[PASS] Both ledgers preserved")

    print("===== E: UNTRACKED SECOND SAMPLE =====")

    checkpoint = transaction.savepoint(optimistic=True)

    b.setResult("77.77")

    try:

        apply_ajax_save_queue(view, queue)

    except ValueError as exc:

        require(
            str(exc) == "Untracked scientific modification",
            "Unexpected stale ledger rejection",
        )

    else:
        raise RuntimeError("Stale scientific data accepted")

    require(
        a.getResult() == "12.34",
        "First sample changed",
    )

    require(
        b.getResult() == "77.77",
        "Untracked result overwritten",
    )

    require(
        tuple(read_ledger(item) for item in samples)
        == current["ledgers"],
        "Untracked modification altered scientific history",
    )

    checkpoint.rollback()

    require(
        capture() == current,
        "Stale sample rollback failed",
    )

    print("[PASS] Stale scientific evidence refused")

    print("===== F: COMPLETE AJAX ROLLBACK =====")

    baseline.rollback()

    require(
        capture() == initial,
        "Original AJAX baseline not restored",
    )

    print("[PASS] Original results and ledgers restored")
    print("[PASS] C08.3.1 native AJAX qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] AJAX qualification data aborted")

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

    print("===== A: WORKSHEET ADAPTER RESOLUTION =====")

    adapter = queryMultiAdapter(
        (worksheet, request),
        interface=IWorkflowActionAdapter,
        name="workflow_action_submit",
    )

    require(
        isinstance(adapter, TrimetaSubmitAdapter),
        "Incorrect worksheet adapter",
    )

    print("[PASS] Trimeta worksheet adapter selected")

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
            "analysis_states": tuple(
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
            "fingerprints": tuple(
                protected_scientific_snapshot(item)[2]
                for item in samples
            ),
        }

    initial = capture()

    baseline = transaction.savepoint(optimistic=True)

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)

    print("===== B: FOREIGN SAMPLE CONTEXT CONTROL =====")

    sample_adapter = queryMultiAdapter(
        (samples[0], request),
        interface=IWorkflowActionAdapter,
        name="workflow_action_submit",
    )

    request.form["Result"] = {
        uid_b: "99.99",
    }

    try:
        sample_adapter._submit([b])

    except Unauthorized:
        print("[PASS] Foreign sample analysis refused")

    else:
        raise RuntimeError("Foreign analysis accepted")

    require(
        capture() == initial,
        "Foreign sample rejection changed data",
    )

    print("===== C: REAL PARTIAL WORKFLOW FAILURE =====")

    request.form["Result"] = {
        uid_a: "12.34",
        uid_b: "",
    }

    transitions = []

    original_do_action = adapter.do_action

    def observed_action(action, objects):

        transitioned = original_do_action(
            action, objects
        )

        transitions.append((
            api.get_uid(objects[0]),
            len(transitioned),
        ))

        return transitioned

    adapter.do_action = observed_action

    try:

        try:
            adapter._submit(analyses)

        except ValueError as exc:

            require(
                str(exc) == "Native scientific submission failed",
                "Unexpected workflow exception: {}".format(exc),
            )

        else:
            raise RuntimeError("Partial batch accepted")

    finally:
        adapter.do_action = original_do_action

    print("Native transition results: {}".format(
        transitions
    ))

    require(
        transitions == [(uid_a, 1), (uid_b, 0)],
        "Expected first success and second native refusal",
    )

    require(
        capture() == initial,
        "Partial workflow failure was not fully rolled back",
    )

    print("[PASS] First native transition succeeded")
    print("[PASS] Second native transition refused")
    print("[PASS] Both results restored")
    print("[PASS] Both ledgers restored")
    print("[PASS] Both sample workflows restored")
    print("[PASS] Worksheet workflow restored")
    print("[PASS] Native submitted markers restored")

    print("===== D: COMPLETE WORKSHEET SUBMISSION =====")

    request.form["Result"] = {
        uid_a: "12.34",
        uid_b: "56.78",
    }

    submitted = adapter._submit(analyses)

    require(
        len(submitted) == 2,
        "Incomplete worksheet submission",
    )

    current = capture()

    require(
        current["results"] == ("12.34", "56.78"),
        "Incorrect saved results",
    )

    require(
        current["analysis_states"]
        == ("to_be_verified", "to_be_verified"),
        "Incorrect analysis workflow states",
    )

    require(
        current["sample_states"]
        == ("to_be_verified", "to_be_verified"),
        "Incorrect sample workflow states",
    )

    require(
        current["submitted"] == (True, True),
        "Missing native submission markers",
    )

    for previous, record, fingerprint in zip(
        initial["ledgers"],
        current["ledgers"],
        current["fingerprints"],
    ):

        require(
            record["snapshot"][1]
            == previous["snapshot"][1] + 1,
            "Incorrect scientific revision",
        )

        require(
            record["snapshot"][2] == fingerprint,
            "Scientific fingerprint mismatch",
        )

        require(
            record["revisions"][:-1]
            == previous["revisions"],
            "Scientific history modified",
        )

        require(
            record["revisions"][-1]["actor_id"]
            == "d16_admin",
            "Incorrect contributor",
        )

    print("Worksheet final state: {}".format(
        current["worksheet_state"]
    ))

    print("[PASS] Both analyses submitted")
    print("[PASS] Both sample workflows advanced")
    print("[PASS] Both scientific revisions advanced")
    print("[PASS] Both fingerprints current")

    print("===== E: COMPLETE ROLLBACK =====")

    baseline.rollback()

    require(
        capture() == initial,
        "Original scientific baseline not restored",
    )

    print("[PASS] Complete worksheet baseline restored")
    print("[PASS] C08.2 worksheet qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Worksheet qualification data aborted")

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


    import json

    from AccessControl import Unauthorized
    from zExceptions import Forbidden
    from ZPublisher.HTTPRequest import HTTPRequest

    from plone.protect.authenticator import createToken

    from senaite.trimeta.samplefields.security.http import (
        ScientificListingMixin,
    )

    from senaite.trimeta.samplefields.security.ledger import (
        read_ledger,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)

    require(
        isinstance(request, HTTPRequest),
        "Real HTTPRequest required",
    )

    print("[PASS] Native HTTP module imported")
    print("[PASS] Real HTTPRequest confirmed")

    analyses = tuple(
        api.get_object(item)
        for item in worksheet.getAnalyses(full_objects=True)
    )

    require(
        len(analyses) == 2,
        "Expected two worksheet analyses",
    )

    a, b = analyses

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)

    sample_a = a.getRequest()
    sample_b = b.getRequest()

    def capture():

        return {
            "results": (
                a.getResult(),
                b.getResult(),
            ),
            "ledgers": (
                read_ledger(sample_a),
                read_ledger(sample_b),
            ),
            "fingerprints": (
                protected_scientific_snapshot(sample_a)[2],
                protected_scientific_snapshot(sample_b)[2],
            ),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in (
                    a, b, sample_a, sample_b, worksheet
                )
            ),
        }

    baseline = capture()

    checkpoint = transaction.savepoint(
        optimistic=True
    )

    token = createToken()

    require(
        bool(token),
        "Native CSRF token missing",
    )

    print("[PASS] Native authenticator token generated")

    def prepare_request(queue, method="POST", csrf=None):

        request.form.pop("_authenticator", None)
        request.other.pop("_authenticator", None)

        request.environ.pop("HTTP_X_CSRF_TOKEN", None)
        request.other.pop("HTTP_X_CSRF_TOKEN", None)

        request.environ["REQUEST_METHOD"] = method

        request.set("REQUEST_METHOD", method)

        request.environ["CONTENT_TYPE"] = "application/json"

        if csrf is not None:

            request.environ["HTTP_X_CSRF_TOKEN"] = csrf

        request.set(
            "BODY",
            json.dumps({"save_queue": queue}),
        )

        request.response.setStatus(200)

        require(
            request.get("REQUEST_METHOD") == method,
            "Incorrect HTTP method",
        )

        require(
            request.getHeader("X-CSRF-TOKEN") == csrf,
            "Incorrect CSRF header",
        )

    def resolve(context, name):

        view = queryMultiAdapter(
            (context, request),
            name=name,
        )

        require(
            view is not None,
            "Scientific browser view missing",
        )

        require(
            isinstance(view, ScientificListingMixin),
            "Scientific HTTP mixin not selected",
        )

        return view

    def execute(context, name, queue, method="POST", csrf=None):

        prepare_request(queue, method, csrf)

        view = resolve(context, name)

        view.publishTraverse(request, "set_fields")

        return json.loads(view())

    def expect_denial(callback, previous):

        try:
            callback()

        except (Unauthorized, Forbidden, ValueError):

            pass

        else:

            raise RuntimeError(
                "Forbidden HTTP operation accepted"
            )

        require(
            capture() == previous,
            "Rejected HTTP operation modified scientific evidence",
        )

    def check_current():

        current = capture()

        for ledger, fingerprint in zip(
            current["ledgers"],
            current["fingerprints"],
        ):

            require(
                ledger["snapshot"][2] == fingerprint,
                "Scientific HTTP fingerprint mismatch",
            )

        require(
            current["states"] == baseline["states"],
            "Unexpected workflow modification",
        )

    print("===== A: SCIENTIFIC VIEW RESOLUTION =====")

    for context, names in (
        (
            sample_a,
            (
                "table_lab_analyses",
                "table_field_analyses",
                "table_qc_analyses",
            ),
        ),
        (
            worksheet,
            (
                "analyses_classic_view",
                "analyses_transposed_view",
            ),
        ),
    ):

        for name in names:

            resolve(context, name)

            print("[PASS] Scientific HTTP view: {}".format(name))

    queue = {
        uid_a: {"Result": "12.34"},
    }

    print("===== B: HTTP GET REFUSAL =====")

    expect_denial(
        lambda: execute(
            worksheet,
            "analyses_classic_view",
            queue,
            method="GET",
            csrf=token,
        ),
        baseline,
    )

    print("[PASS] GET mutation refused")

    print("===== C: MISSING CSRF TOKEN =====")

    expect_denial(
        lambda: execute(
            worksheet,
            "analyses_classic_view",
            queue,
        ),
        baseline,
    )

    print("[PASS] Missing CSRF token refused")

    print("===== D: INVALID CSRF TOKEN =====")

    expect_denial(
        lambda: execute(
            worksheet,
            "analyses_classic_view",
            queue,
            csrf="invalid-token",
        ),
        baseline,
    )

    print("[PASS] Invalid CSRF token refused")

    print("===== E: READ-ONLY QC CONTROL =====")

    expect_denial(
        lambda: execute(
            sample_a,
            "table_qc_analyses",
            queue,
            csrf=token,
        ),
        baseline,
    )

    print("[PASS] QC listing mutation refused")

    print("===== F: FOREIGN SAMPLE CONTROL =====")

    expect_denial(
        lambda: execute(
            sample_a,
            "table_lab_analyses",
            {uid_b: {"Result": "99"}},
            csrf=token,
        ),
        baseline,
    )

    print("[PASS] Foreign sample mutation refused")

    print("===== G: VALID CLASSIC WORKSHEET REQUEST =====")

    response = execute(
        worksheet,
        "analyses_classic_view",
        {
            uid_a: {"Result": "12.34"},
            uid_b: {"Result": "56.78"},
        },
        csrf=token,
    )

    require(
        set(response["uids"]) == set([uid_a, uid_b]),
        "Incorrect JSON response UIDs",
    )

    require(
        response["count"] == len(response["folderitems"]),
        "Incorrect JSON response count",
    )

    require(
        capture()["results"] == ("12.34", "56.78"),
        "Incorrect persisted scientific results",
    )

    check_current()

    current = capture()

    for old, new in zip(
        baseline["ledgers"],
        current["ledgers"],
    ):

        require(
            new["snapshot"][1] == old["snapshot"][1] + 1,
            "Scientific revision not recorded",
        )

    print("[PASS] Classic worksheet JSON response valid")
    print("[PASS] Both scientific revisions recorded")

    print("===== H: VALID TRANSPOSED WORKSHEET REQUEST =====")

    response = execute(
        worksheet,
        "analyses_transposed_view",
        {uid_a: {"Result": "15.72"}},
        csrf=token,
    )

    require(
        uid_a in response["uids"],
        "Transposed response missing analysis",
    )

    require(
        capture()["results"] == ("15.72", "56.78"),
        "Incorrect transposed scientific update",
    )

    check_current()

    current = capture()

    print("[PASS] Transposed worksheet response valid")

    print("===== I: VALID SAMPLE TABLE REQUEST =====")

    if a.getPointOfCapture() == "lab":

        table_name = "table_lab_analyses"

    elif a.getPointOfCapture() == "field":

        table_name = "table_field_analyses"

    else:

        raise RuntimeError("Unsupported fixture capture point")

    response = execute(
        sample_a,
        table_name,
        {uid_a: {"Result": "18.25"}},
        csrf=token,
    )

    require(
        uid_a in response["uids"],
        "Sample response missing analysis",
    )

    require(
        capture()["results"] == ("18.25", "56.78"),
        "Incorrect sample table update",
    )

    check_current()

    current = capture()

    print("[PASS] Sample table response valid")

    print("===== J: LATE RESPONSE GENERATION FAILURE =====")

    prepare_request(
        {
            uid_a: {"Result": "80"},
            uid_b: {"Result": "90"},
        },
        csrf=token,
    )

    view = resolve(
        worksheet,
        "analyses_classic_view",
    )

    original_folderitems = view.get_folderitems

    def failing_folderitems():

        require(
            capture()["results"] == ("80", "90"),
            "Scientific writes not executed",
        )

        raise RuntimeError(
            "Injected HTTP response generation failure"
        )

    view.get_folderitems = failing_folderitems

    try:

        view.publishTraverse(request, "set_fields")

        try:

            view()

        except RuntimeError as exc:

            require(
                str(exc)
                == "Injected HTTP response generation failure",
                "Unexpected HTTP failure",
            )

        else:

            raise RuntimeError(
                "Late HTTP failure not detected"
            )

    finally:

        view.get_folderitems = original_folderitems

    require(
        capture() == current,
        "HTTP response rollback incomplete",
    )

    print("[PASS] Scientific writes rolled back after response failure")

    print("===== K: JSON SERIALIZATION FAILURE =====")

    prepare_request(
        {uid_a: {"Result": "123"}},
        csrf=token,
    )

    view = resolve(
        worksheet,
        "analyses_classic_view",
    )

    original_folderitems = view.get_folderitems

    def invalid_folderitems():

        require(
            a.getResult() == "123",
            "Scientific write not executed",
        )

        return [
            {("invalid", "json", "key"): "value"},
        ]

    view.get_folderitems = invalid_folderitems

    try:

        view.publishTraverse(request, "set_fields")

        try:

            view()

        except TypeError:

            pass

        else:

            raise RuntimeError(
                "JSON serialization failure not detected"
            )

    finally:

        view.get_folderitems = original_folderitems

    require(
        capture() == current,
        "Serialization rollback incomplete",
    )

    print("[PASS] JSON serialization failure rolled back")
    print("[PASS] Scientific ledger preserved")

    print("===== L: COMPLETE HTTP QUALIFICATION ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Original scientific state not restored",
    )

    print("[PASS] Original scientific baseline restored")
    print("[PASS] Scientific HTTP qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] HTTP qualification fixtures aborted")

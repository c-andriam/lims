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


    import uuid

    from AccessControl import getSecurityManager
    from AccessControl.SpecialUsers import nobody

    from AccessControl.SecurityManagement import (
        newSecurityManager,
        setSecurityManager,
    )

    from senaite.core.permissions import (
        EditResults,
        FieldEditAnalysisResult,
    )

    admin_manager = getSecurityManager()

    admin_token = token

    def create_user(role):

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
            "Temporary user missing",
        )

        return user.__of__(site.acl_users)

    users = dict(
        (role, create_user(role))
        for role in (
            "Analyst",
            "LabClerk",
            "Verifier",
            "Client",
        )
    )

    analyst = users["Analyst"]
    analyst_id = analyst.getId()

    for item in (a, b):
        item.setAnalyst(analyst_id)

    require(
        capture() == baseline,
        "Analyst assignment changed scientific evidence",
    )

    def login(user, role):

        newSecurityManager(request, user)

        manager = getSecurityManager()

        roles = manager.getUser().getRolesInContext(a)

        require(
            role in roles,
            "Expected role missing: {}".format(role),
        )

        require(
            "Manager" not in roles
            and "Site Administrator" not in roles,
            "Unexpected administrative privilege",
        )

        if role != "Anonymous":

            require(
                manager.getUser().getId() == user.getId(),
                "Incorrect effective identity",
            )

        print("Effective role: {}".format(role))

        return manager

    def strict_denial(callback, previous):

        try:

            callback()

        except (Unauthorized, Forbidden) as exc:

            print("Security rejection: {}".format(
                type(exc).__name__
            ))

        else:

            raise RuntimeError(
                "Unauthorized HTTP mutation accepted"
            )

        # Inspect scientific evidence under the qualification
        # administrator, not the restricted identity under test.
        tested_manager = getSecurityManager()

        try:

            setSecurityManager(admin_manager)

            require(
                capture() == previous,
                "Rejected request changed scientific evidence",
            )

        finally:

            setSecurityManager(tested_manager)

        require(
            getSecurityManager() is tested_manager,
            "Tested security identity not restored",
        )

        print("[PASS] Independent integrity check completed")

    def save_as(user, role, queue):

        login(user, role)

        try:

            return execute(
                worksheet,
                "analyses_classic_view",
                queue,
                csrf=createToken(),
            )

        finally:

            setSecurityManager(admin_manager)

    print("===== A: REAL ANALYST HTTP SAVE =====")

    response = save_as(
        analyst,
        "Analyst",
        {
            uid_a: {"Result": "12.34"},
            uid_b: {"Result": "56.78"},
        },
    )

    require(
        set(response["uids"]) == set([uid_a, uid_b]),
        "Incorrect Analyst response UIDs",
    )

    require(
        capture()["results"] == ("12.34", "56.78"),
        "Incorrect Analyst results",
    )

    check_current()

    current = capture()

    for previous, ledger in zip(
        baseline["ledgers"],
        current["ledgers"],
    ):

        require(
            ledger["snapshot"][1]
            == previous["snapshot"][1] + 1,
            "Missing scientific revision",
        )

        require(
            ledger["revisions"][-1]["actor_id"]
            == analyst_id,
            "Incorrect scientific contributor",
        )

        require(
            ledger["revisions"][:-1]
            == previous["revisions"],
            "Previous scientific history changed",
        )

    print("[PASS] Authorized Analyst HTTP save succeeded")
    print("[PASS] Both real scientific contributors recorded")

    print("===== B: CSRF TOKEN FROM ANOTHER IDENTITY =====")

    login(analyst, "Analyst")

    try:

        analyst_token = createToken()

        require(
            analyst_token != admin_token,
            "CSRF tokens not separated by identity",
        )

        strict_denial(
            lambda: execute(
                worksheet,
                "analyses_classic_view",
                {uid_a: {"Result": "99"}},
                csrf=admin_token,
            ),
            current,
        )

    finally:

        setSecurityManager(admin_manager)

    print("[PASS] Foreign identity CSRF token refused")

    print("===== C: ATOMIC FIELD PERMISSION CONTROL =====")

    restriction = transaction.savepoint(
        optimistic=True
    )

    try:

        b.manage_permission(
            FieldEditAnalysisResult,
            roles=["Manager"],
            acquire=0,
        )

        manager = login(analyst, "Analyst")

        require(
            manager.checkPermission(EditResults, a),
            "First analysis editing unavailable",
        )

        require(
            manager.checkPermission(
                FieldEditAnalysisResult, a
            ),
            "First result editing unavailable",
        )

        require(
            not manager.checkPermission(
                FieldEditAnalysisResult, b
            ),
            "Second result restriction ineffective",
        )

        prepare_request(
            {
                uid_a: {"Result": "80"},
                uid_b: {"Result": "90"},
            },
            csrf=createToken(),
        )

        view = resolve(
            worksheet,
            "analyses_classic_view",
        )

        original_set_field = view.set_field
        native_calls = []

        def observed_set_field(obj, name, value):

            native_calls.append(
                api.get_uid(obj)
            )

            return original_set_field(
                obj, name, value
            )

        view.set_field = observed_set_field

        try:

            view.publishTraverse(
                request, "set_fields"
            )

            strict_denial(
                lambda: view(),
                current,
            )

            require(
                not native_calls,
                "Native mutation executed before full authorization",
            )

        finally:

            view.set_field = original_set_field

        print("[PASS] Entire forbidden queue refused")
        print("[PASS] No native write executed")

    finally:

        setSecurityManager(admin_manager)
        restriction.rollback()

    require(
        capture() == current,
        "Permission test changed scientific evidence",
    )

    print("===== D: NON-EDITING ROLE CONTROLS =====")

    for role in (
        "LabClerk",
        "Verifier",
        "Client",
    ):

        user = users[role]

        manager = login(user, role)

        try:

            can_edit = manager.checkPermission(
                EditResults, a
            )

            can_edit_result = manager.checkPermission(
                FieldEditAnalysisResult, a
            )

            print("EditResults: {}".format(can_edit))

            print("FieldEditAnalysisResult: {}".format(
                can_edit_result
            ))

            require(
                not (can_edit and can_edit_result),
                "Role unexpectedly authorized to edit results",
            )

            strict_denial(
                lambda: execute(
                    worksheet,
                    "analyses_classic_view",
                    {uid_a: {"Result": "999"}},
                    csrf=createToken(),
                ),
                current,
            )

            print("[PASS] Unauthorized role refused: {}".format(
                role
            ))

        finally:

            setSecurityManager(admin_manager)

    print("===== E: ANONYMOUS HTTP CONTROL =====")

    login(nobody, "Anonymous")

    try:

        strict_denial(
            lambda: execute(
                worksheet,
                "analyses_classic_view",
                {uid_a: {"Result": "999"}},
                csrf=createToken(),
            ),
            current,
        )

    finally:

        setSecurityManager(admin_manager)

    print("[PASS] Anonymous HTTP mutation refused")

    print("===== F: UNQUALIFIED INTERACTIVE HANDLERS =====")

    login(analyst, "Analyst")

    try:

        for handler in (
            "_on_method_change",
            "_on_unit_change",
        ):

            prepare_request(
                {},
                csrf=createToken(),
            )

            request.set(
                "BODY",
                json.dumps({
                    "handler": handler,
                    "data": {},
                }),
            )

            view = resolve(
                sample_a,
                "table_lab_analyses",
            )

            view.publishTraverse(
                request, "on_change"
            )

            strict_denial(
                lambda: view(),
                current,
            )

            print("[PASS] Unqualified handler refused: {}".format(
                handler
            ))

    finally:

        setSecurityManager(admin_manager)

    print("===== G: VALID ANALYST SAVE AFTER REFUSALS =====")

    save_as(
        analyst,
        "Analyst",
        {uid_a: {"Result": "15.72"}},
    )

    check_current()

    final = capture()

    require(
        final["results"] == ("15.72", "56.78"),
        "Valid save after refusal failed",
    )

    require(
        final["ledgers"][0]["snapshot"][1]
        == current["ledgers"][0]["snapshot"][1] + 1,
        "Unexpected revision count",
    )

    require(
        final["ledgers"][1]
        == current["ledgers"][1],
        "Unmodified sample ledger changed",
    )

    print("[PASS] Authorized save remains operational")
    print("[PASS] Rejected requests created no revision")

    print("===== H: COMPLETE ROLE QUALIFICATION ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Original scientific baseline not restored",
    )

    print("[PASS] Scientific baseline restored")
    print("[PASS] HTTP role qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary users and fixtures aborted")

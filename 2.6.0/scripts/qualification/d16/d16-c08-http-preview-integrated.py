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

    fixture_record = make_record()
    fixture_record["NumSamples"] = 2

    samples = sorted(
        view.create_samples([fixture_record]),
        key=lambda item: item.getId(),
    )

    for sample in samples:

        record = read_ledger(sample)

        require(
            record.get("metadata_lock_version") == 1,
            "Fixture ledger not versioned",
        )

        require(
            record.get("result_metadata_locks") == (),
            "Unexpected initial fixture locks",
        )

    print("[PASS] Fresh versioned scientific fixtures created")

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


    import inspect


    from copy import deepcopy

    print("===== A: DISCOVER NATIVE METHOD FOLDER =====")


    setup = site.bika_setup

    types_tool = site.portal_types

    print("===== REGISTERED METHOD CONTENT TYPES =====")

    method_container_types = set()

    for fti in types_tool.listTypeInfo():

        type_id = fti.getId()

        allowed = tuple(
            fti.getProperty(
                "allowed_content_types", ()
            ) or ()
        )

        if "method" in type_id.lower() or "Method" in allowed:

            print("Type: {}".format(type_id))

            print("Allowed content types: {!r}".format(
                allowed
            ))

            print("Filter content types: {!r}".format(
                fti.getProperty(
                    "filter_content_types", None
                )
            ))

        if "Method" in allowed:

            method_container_types.add(type_id)

    print("Declared method container types: {!r}".format(
        sorted(method_container_types)
    ))

    print("===== ACTUAL NATIVE FOLDERS =====")

    folders = (
        list(site.objectValues())
        + list(setup.objectValues())
    )

    candidates = {}

    for folder in folders:

        portal_type = getattr(
            folder, "portal_type", None
        )

        if not portal_type:
            continue

        folder_path = "/".join(
            folder.getPhysicalPath()
        )

        allowed_types = getattr(
            folder, "allowedContentTypes", None
        )

        if not callable(allowed_types):
            continue

        allowed = [
            item.getId()
            for item in allowed_types()
        ]

        print("Path: {}".format(folder_path))

        print("Portal type: {}".format(
            portal_type
        ))

        print("Method creation allowed: {}".format(
            "Method" in allowed
        ))

        if "Method" not in allowed:
            continue

        if (
            portal_type in method_container_types
            or "method" in portal_type.lower()
            or "method" in folder.getId().lower()
        ):

            candidates[folder_path] = folder

            print("[CANDIDATE] {}".format(
                folder_path
            ))

    print("===== METHOD FOLDER RESOLUTION =====")

    print("Candidates: {!r}".format(
        sorted(candidates)
    ))

    require(
        len(candidates) == 1,
        "Native method folder resolution remains ambiguous",
    )

    method_folder = candidates.values()[0]

    print("Selected native folder: {}".format(
        method_folder.getPhysicalPath()
    ))

    print("[PASS] Native method folder identified")

    print("===== B: CREATE REAL METHOD AND UNIT FIXTURE =====")

    service = a.getAnalysisService()

    allowed_method = api.create(
        method_folder,
        "Method",
        title="D16 authorized method",
    )

    foreign_method = api.create(
        method_folder,
        "Method",
        title="D16 unauthorized method",
    )

    method_uid = api.get_uid(allowed_method)
    foreign_uid = api.get_uid(foreign_method)

    require(
        api.is_active(allowed_method),
        "Qualification method is inactive",
    )

    service.setMethods([method_uid])

    service.reindexObject()

    unit_choices = [
        {"value": "mg/L"},
        {"value": "g/L"},
        {"value": "mg&L"},
    ]

    a.setUnitChoices(deepcopy(unit_choices))

    a.reindexObject()

    require(
        method_uid in [
            api.get_uid(item)
            for item in a.getAllowedMethods()
        ],
        "Native method configuration failed",
    )

    require(
        foreign_uid not in [
            api.get_uid(item)
            for item in a.getAllowedMethods()
        ],
        "Foreign method unexpectedly authorized",
    )

    require(
        set(item["value"] for item in a.getUnitChoices())
        == set(["mg/L", "g/L", "mg&L"]),
        "Native unit configuration failed",
    )

    print("Allowed method: {}".format(method_uid))
    print("Foreign method: {}".format(foreign_uid))
    print("Unit choices: {!r}".format(a.getUnitChoices()))

    check_current()

    def capture_preview():

        return {
            "scientific": capture(),
            "method": a.getRawMethod(),
            "unit": a.getUnit(),
            "instrument": a.getInstrument(),
            "unit_choices": deepcopy(a.getUnitChoices()),
            "service_methods": tuple(
                api.get_uid(item)
                for item in service.getMethods()
            ),
        }

    fixture_baseline = capture_preview()

    print("[PASS] Real scientific fixture configured")

    table_name = (
        "table_field_analyses"
        if a.getPointOfCapture() == "field"
        else "table_lab_analyses"
    )

    def preview(
        handler,
        value,
        context=None,
        name=None,
        uid=None,
        row_uid=None,
        csrf=True,
        http_method="POST",
    ):

        context = (
            sample_a if context is None else context
        )

        name = table_name if name is None else name

        uid = uid_a if uid is None else uid

        row_uid = uid if row_uid is None else row_uid

        login(analyst, "Analyst")

        try:

            prepare_request(
                {},
                method=http_method,
                csrf=createToken() if csrf else None,
            )

            payload = {
                "handler": handler,
                "data": {
                    "uid": uid,
                    "value": value,
                    "item": {
                        "uid": row_uid,
                        "Result": "CLIENT_UNSAVED_VALUE",
                        "after": {
                            "Result": "UNTRUSTED_CLIENT_HTML",
                        },
                        "choices": {},
                    },
                },
            }

            request.set(
                "BODY",
                json.dumps(payload),
            )

            view = resolve(context, name)

            view.publishTraverse(
                request,
                "on_change",
            )

            return json.loads(view())

        finally:

            setSecurityManager(admin_manager)

    def assert_preserved():

        require(
            capture_preview() == fixture_baseline,
            "Preview modified persistent scientific data",
        )

    def check_response(response):

        require(
            response.get("count") == 1,
            "Expected one preview row",
        )

        rows = response.get("folderitems")

        require(
            isinstance(rows, list) and len(rows) == 1,
            "Invalid preview response",
        )

        row = rows[0]

        require(
            row.get("uid") == uid_a,
            "Incorrect preview analysis UID",
        )

        serialized = json.dumps(response)

        require(
            "UNTRUSTED_CLIENT_HTML" not in serialized,
            "Untrusted client HTML returned",
        )

        require(
            "Result" not in row,
            "Preview would replace pending result",
        )

        assert_preserved()

        return row

    def deny(callback):

        strict_denial(
            callback,
            fixture_baseline["scientific"],
        )

        assert_preserved()

    print("===== C: AUTHORIZED METHOD PREVIEW =====")

    row = check_response(
        preview(
            "_on_method_change",
            method_uid,
        )
    )

    require(
        "Instrument" in row.get("choices", {}),
        "Instrument choices missing",
    )

    print("Instrument choices: {!r}".format(
        row["choices"]["Instrument"]
    ))

    print("[PASS] Authorized method preview returned")
    print("[PASS] Method not persistently modified")

    print("===== D: AUTHORIZED UNIT PREVIEW =====")

    row = check_response(
        preview(
            "_on_unit_change",
            "mg/L",
        )
    )

    require(
        "mg/L" in row["after"]["Result"],
        "Incorrect rendered scientific unit",
    )

    print("Unit HTML: {}".format(
        row["after"]["Result"]
    ))

    print("[PASS] Authorized unit rendered")
    print("[PASS] Scientific unit not persistently modified")

    print("===== E: HTML ESCAPING CONTROL =====")

    row = check_response(
        preview(
            "_on_unit_change",
            "mg&L",
        )
    )

    rendered = row["after"]["Result"]

    require(
        "mg&amp;L" in rendered,
        "Scientific unit HTML was not escaped",
    )

    require(
        "mg&L" not in rendered,
        "Raw HTML-sensitive unit returned",
    )

    print("Escaped unit HTML: {}".format(rendered))

    print("[PASS] HTML-sensitive unit safely rendered")

    print("===== F: UNAUTHORIZED SCIENTIFIC CHOICES =====")

    deny(
        lambda: preview(
            "_on_method_change",
            foreign_uid,
        )
    )

    print("[PASS] Unconfigured method refused")

    deny(
        lambda: preview(
            "_on_unit_change",
            "unknown-unit",
        )
    )

    print("[PASS] Unknown unit refused")

    deny(
        lambda: preview(
            "_on_unit_change",
            "<b>invalid-unit</b>",
        )
    )

    print("[PASS] Unconfigured HTML unit refused")

    print("===== G: HANDLER AND CONTEXT CONTROLS =====")

    deny(
        lambda: preview(
            "set_field",
            "mg/L",
        )
    )

    print("[PASS] Unapproved handler refused")

    deny(
        lambda: preview(
            "_on_unit_change",
            "mg/L",
            uid=uid_b,
        )
    )

    print("[PASS] Foreign sample preview refused")

    deny(
        lambda: preview(
            "_on_unit_change",
            "mg/L",
            row_uid=uid_b,
        )
    )

    print("[PASS] Mismatched row UID refused")

    print("===== H: HTTP AND CSRF CONTROLS =====")

    deny(
        lambda: preview(
            "_on_unit_change",
            "mg/L",
            http_method="GET",
        )
    )

    print("[PASS] GET preview refused")

    deny(
        lambda: preview(
            "_on_unit_change",
            "mg/L",
            csrf=False,
        )
    )

    print("[PASS] Preview without CSRF refused")

    print("===== I: INDIVIDUAL FIELD PERMISSIONS =====")

    restriction = transaction.savepoint(
        optimistic=True
    )

    try:

        a.manage_permission(
            FieldEditAnalysisResult,
            roles=["Manager"],
            acquire=0,
        )

        deny(
            lambda: preview(
                "_on_unit_change",
                "mg/L",
            )
        )

        print("[PASS] Forbidden field preview refused")

    finally:

        restriction.rollback()

    assert_preserved()

    print("===== J: CLASSIC WORKSHEET PREVIEW =====")

    row = check_response(
        preview(
            "_on_method_change",
            method_uid,
            context=worksheet,
            name="analyses_classic_view",
        )
    )

    require(
        "Instrument" in row.get("choices", {}),
        "Classic instrument choices missing",
    )

    print("[PASS] Classic worksheet preview valid")

    print("===== K: TRANSPOSED WORKSHEET PREVIEW =====")

    row = check_response(
        preview(
            "_on_method_change",
            method_uid,
            context=worksheet,
            name="analyses_transposed_view",
        )
    )

    require(
        "Instrument" in row.get("choices", {}),
        "Transposed instrument choices missing",
    )

    print("[PASS] Transposed worksheet preview valid")

    print("===== L: COMPLETE SCIENTIFIC ROLLBACK =====")

    assert_preserved()

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Original scientific baseline not restored",
    )

    print("[PASS] No preview created a scientific revision")
    print("[PASS] Original scientific evidence restored")
    print("[PASS] Scientific preview qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary methods and fixtures aborted")

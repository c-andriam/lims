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


    method_folder = site.methods

    require(
        method_folder.portal_type == "Methods",
        "Unexpected method folder",
    )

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



    def save_method(value):
        login(analyst, "Analyst")

        try:
            return execute(
                sample_a,
                table_name,
                {uid_a: {"Method": value}},
                csrf=createToken(),
            )
        finally:
            setSecurityManager(admin_manager)


    print("===== A: NATIVE INSTRUMENT FIXTURE =====")

    instrument_folder = site.bika_setup.bika_instruments

    compatible = api.create(
        instrument_folder,
        "Instrument",
        title="D16 compatible instrument",
    )

    incompatible = api.create(
        instrument_folder,
        "Instrument",
        title="D16 incompatible instrument",
    )


    from DateTime import DateTime

    now = DateTime()

    for instrument in (compatible, incompatible):

        certificate = api.create(
            instrument,
            "InstrumentCertification",
            title="D16 temporary qualification certificate",
        )

        certificate.setInstrument(api.get_uid(instrument))
        certificate.setInternal(True)
        certificate.setDate(now - 1)
        certificate.setValidFrom(now - 1)
        certificate.setValidTo(now + 30)
        certificate.reindexObject()

        require(certificate.isValid(), "Invalid certificate")

        require(
            instrument.getLatestValidCertification() is not None,
            "Certificate not recognized",
        )

        print("[PASS] Native certificate valid")
        print("Out of date: {}".format(instrument.isOutOfDate()))
        print("QC valid: {}".format(instrument.isQCValid()))
        print("Calibration disposal: {}".format(
            instrument.getDisposeUntilNextCalibrationTest()
        ))

    compatible_uid = api.get_uid(compatible)
    incompatible_uid = api.get_uid(incompatible)

    allowed_method.setInstruments([compatible_uid])

    service.setInstruments([
        compatible_uid,
        incompatible_uid,
    ])

    service.reindexObject()

    for instrument in (compatible, incompatible):
        instrument.reindexObject()

        print("Instrument: {}".format(api.get_title(instrument)))
        print("Active: {}".format(api.is_active(instrument)))
        print("Valid: {}".format(instrument.isValid()))

        require(api.is_active(instrument), "Inactive fixture")
        require(instrument.isValid(), "Invalid native instrument fixture")


    foreign_method.setInstruments([incompatible_uid])

    service.setMethods([method_uid, foreign_uid])
    service.reindexObject()

    check_current()

    def save(fields):

        login(analyst, "Analyst")

        try:
            return execute(
                sample_a,
                table_name,
                {uid_a: fields},
                csrf=createToken(),
            )
        finally:
            setSecurityManager(admin_manager)

    def verify_revision(previous):

        current = capture_preview()

        require(
            current["scientific"]["ledgers"][0]["snapshot"][1]
            == previous["scientific"]["ledgers"][0]["snapshot"][1] + 1,
            "Expected exactly one scientific revision",
        )

        require(
            current["scientific"]["ledgers"][1]
            == previous["scientific"]["ledgers"][1],
            "Foreign sample modified",
        )

        require(
            current["scientific"]["results"]
            == previous["scientific"]["results"],
            "Results modified",
        )

        check_current()

        return current


    from decimal import Decimal

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )

    from senaite.trimeta.samplefields.security.ledger import (
        get_metadata_locks,
    )

    unit = "mg/L" if a.getUnit() != "mg/L" else "g/L"

    save({
        "Method": method_uid,
        "Instrument": compatible_uid,
        "Unit": unit,
    })

    print("===== NATIVE SUBMIT COMPATIBILITY =====")

    reference = capture_preview()

    def submit(fields, method="POST", csrf=True):

        login(analyst, "Analyst")

        original_form = dict(request.form)

        try:

            token = createToken() if csrf is True else csrf

            prepare_request(
                {},
                method=method,
                csrf=token,
            )

            request.form.clear()

            if token is not None:
                request.form["_authenticator"] = token

            request.form.update(
                (name, {uid_a: value})
                for name, value in fields.items()
            )

            adapter = queryMultiAdapter(
                (worksheet, request),
                IWorkflowActionAdapter,
                name="workflow_action_submit",
            )

            require(
                isinstance(adapter, TrimetaSubmitAdapter),
                "Incorrect registered submission adapter",
            )

            return adapter("submit", [a])

        finally:
            request.form.clear()
            request.form.update(original_form)
            setSecurityManager(admin_manager)




    from zExceptions import Forbidden


    from bika.lims.interfaces import IVerified

    def native_transition(action, user, role, fail_after=False, uid=None):

        login(user, role)

        try:
            prepare_request(
                {},
                method="POST",
                csrf=createToken(),
            )

            request.set("BODY", json.dumps({
                "uids": [uid if uid is not None else uid_a],
                "transition": action,
                "chained_uids": [uid if uid is not None else uid_a],
            }))

            listing = resolve(
                worksheet,
                "analyses_classic_view",
            )

            listing.publishTraverse(request, "do_action_for")



            if not fail_after:
                return json.loads(listing())

            from senaite.trimeta.samplefields.security import (
                replacement as replacement_engine,
            )

            original = replacement_engine.advance_revision

            def fail_revision(*args, **kwargs):
                raise RuntimeError("Injected replacement failure")

            replacement_engine.advance_revision = fail_revision

            try:
                return json.loads(listing())
            finally:
                replacement_engine.advance_revision = original




        finally:
            setSecurityManager(admin_manager)

    print("===== PREPARE NATIVE VERIFICATION =====")

    save({"Result": "12.5"})

    response = native_transition("submit", analyst, "Analyst")

    require(
        api.get_workflow_status_of(a) == "to_be_verified",
        "Initial submission failed",
    )

    ledger_before = read_ledger(sample_a)
    foreign_before = read_ledger(sample_b)
    foreign_state = api.get_workflow_status_of(b)

    verifier = users["Verifier"]

    require(
        verifier.getId() != analyst.getId(),
        "Verifier identity not independent",
    )


    labmanager = create_user("LabManager")
    independent = create_user("LabManager")
    publisher = create_user("Publisher")


    from senaite.trimeta.samplefields.security.lineage import (
        resolve_lineage,
        lineage_fingerprint,
    )
    from senaite.trimeta.samplefields.security.scientific_scope import (
        resolve_sample_analyses,
    )

    original_scope = resolve_sample_analyses(sample_a)

    require(
        lineage_fingerprint(original_scope)
        == ledger_before["snapshot"][2],
        "Existing fingerprint compatibility broken",
    )

    print("[PASS] Existing scientific fingerprint preserved")


    from senaite.trimeta.samplefields.security.ledger import (
        get_metadata_locks,
    )

    failures = []


    from AccessControl import Unauthorized

    print("===== UNAUTHORIZED REPLACEMENT CONTROL =====")

    for action in ("retract", "retest"):

        try:
            native_transition(action, verifier, "Verifier")

        except Unauthorized as exc:
            print("[PASS] Verifier {} refused: {}".format(
                action, exc
            ))

        else:
            raise RuntimeError("Unauthorized replacement accepted")

        require(
            read_ledger(sample_a) == ledger_before,
            "Unauthorized replacement modified ledger",
        )

        require(
            api.get_workflow_status_of(a) == "to_be_verified",
            "Unauthorized replacement modified workflow",
        )

        require(
            len(resolve_sample_analyses(sample_a)) == 1
            and not a.isRetested(),
            "Unauthorized replacement modified scope",
        )

    print("[PASS] Unauthorized operations preserved evidence")

    for action, next_action in (
        ("retract", "retract"), ("retest", "retest"),
        ("retract", "retest"), ("retest", "retract"),
    ):

        print("===== NATIVE AJAX {} =====".format(action.upper()))


        try:
            native_transition(
                action,
                labmanager,
                "LabManager",
                fail_after=True,
            )

        except RuntimeError as exc:
            require(
                str(exc) == "Injected replacement failure",
                "Unexpected replacement failure",
            )

        else:
            raise RuntimeError("Injected failure accepted")

        require(
            read_ledger(sample_a) == ledger_before,
            "Automatic ledger rollback failed",
        )

        require(
            api.get_workflow_status_of(a) == "to_be_verified",
            "Automatic workflow rollback failed",
        )

        require(
            len(resolve_sample_analyses(sample_a)) == 1,
            "Replacement survived rollback",
        )

        require(
            not a.isRetested(),
            "Replacement relation survived rollback",
        )

        print("[PASS] Automatic replacement rollback")

        checkpoint = transaction.savepoint(optimistic=True)

        try:

            response = native_transition(
                action, labmanager, "LabManager"
            )

            print("Transition errors: {!r}".format(
                response.get("errors")
            ))

            print("Original state: {}".format(
                api.get_workflow_status_of(a)
            ))

            require(
                not response.get("errors"),
                "Native transition returned errors",
            )

            retest_uid = a.getRawRetest()

            require(bool(retest_uid), "Missing retest UID")

            replacement = api.get_object_by_uid(retest_uid)

            require(
                replacement is not None,
                "Replacement analysis missing",
            )

            require(
                replacement.getRequest().UID() == sample_a.UID(),
                "Replacement belongs to another sample",
            )

            require(
                set([uid_a, retest_uid]).issubset(
                    set(response.get("uids", []))
                ),
                "Incomplete AJAX response scope",
            )

            print("[PASS] Native replacement created")
            print("[PASS] Both affected UIDs returned")

            print("Replacement state: {}".format(
                api.get_workflow_status_of(replacement)
            ))


            analyses = resolve_sample_analyses(sample_a)

            active, historical, links = resolve_lineage(analyses)

            require(
                len(active) == 1 and active[0].UID() == retest_uid,
                "Incorrect active scientific scope",
            )

            require(
                len(historical) == 1 and historical[0].UID() == uid_a,
                "Incorrect historical scientific scope",
            )

            require(
                links == ((uid_a, retest_uid),),
                "Incorrect scientific lineage",
            )

            fingerprint = lineage_fingerprint(analyses)

            require(
                fingerprint != ledger_before["snapshot"][2],
                "Replacement fingerprint unchanged",
            )

            require(
                lineage_fingerprint(tuple(reversed(analyses)))
                == fingerprint,
                "Non-deterministic scientific fingerprint",
            )

            try:
                resolve_lineage((replacement,))
            except ValueError:
                print("[PASS] Missing lineage parent rejected")
            else:
                raise RuntimeError("Missing lineage parent accepted")

            try:
                resolve_lineage((a,))
            except ValueError:
                print("[PASS] Missing lineage child rejected")
            else:
                raise RuntimeError("Missing lineage child accepted")

            require(
                read_ledger(sample_b) == foreign_before,
                "Foreign ledger modified",
            )


            current = read_ledger(sample_a)

            require(
                current["snapshot"][1]
                == ledger_before["snapshot"][1] + 1,
                "Incorrect replacement revision",
            )

            require(
                current["snapshot"][2] == fingerprint,
                "Replacement fingerprint not recorded",
            )

            require(
                current["revisions"][-1]["actor_id"]
                == labmanager.getId(),
                "Incorrect replacement contributor",
            )

            require(
                get_metadata_locks(current)
                == get_metadata_locks(ledger_before),
                "Historical metadata locks changed",
            )

            require(
                retest_uid not in get_metadata_locks(current),
                "Empty replacement unexpectedly locked",
            )

            print("Revision before: {}".format(
                ledger_before["snapshot"][1]
            ))

            print("Revision after: {}".format(
                current["snapshot"][1]
            ))

            print("[PASS] Scientific revision advanced once")
            print("[PASS] Replacement contributor recorded")
            print("[PASS] Historical metadata locks preserved")
            print("[PASS] Empty replacement remains unlocked")

            print("[PASS] Active scientific scope")
            print("[PASS] Historical scientific scope")
            print("[PASS] Reciprocal scientific lineage")
            print("[PASS] Deterministic lineage fingerprint")
            print("[PASS] Foreign sample preserved")
            print("[PASS] {} lineage qualified".format(action))

            from senaite.trimeta.samplefields.security.revision import (
                apply_scientific_mutation,
            )

            print("===== REPLACEMENT RESULT MUTATION =====")

            login(analyst, "Analyst")

            try:

                prepare_request(
                    {},
                    method="POST",
                    csrf=createToken(),
                )

                request.set("BODY", json.dumps({
                    "save_queue": {
                        retest_uid: {"Result": "13.5"},
                    },
                }))

                listing = resolve(
                    worksheet,
                    "analyses_classic_view",
                )

                listing.publishTraverse(request, "set_fields")

                response = json.loads(listing())

                require(
                    retest_uid in response.get("uids", []),
                    "Replacement missing from AJAX response",
                )

                snapshot = read_ledger(sample_a)["snapshot"]

                print("[PASS] Native AJAX replacement result saved")


                require(
                    snapshot[1] == current["snapshot"][1] + 1,
                    "Replacement result revision incorrect",
                )

                require(
                    str(replacement.getResult()) == "13.5",
                    "Replacement result missing",
                )

                require(
                    str(a.getResult()) == "12.5",
                    "Historical result changed",
                )

                updated = read_ledger(sample_a)

                require(
                    set(get_metadata_locks(updated))
                    == set([uid_a, retest_uid]),
                    "Incorrect historical and replacement locks",
                )

                require(
                    updated["snapshot"][2]
                    == lineage_fingerprint(
                        resolve_sample_analyses(sample_a)
                    ),
                    "Updated fingerprint inconsistent",
                )

                print("[PASS] Replacement result recorded")
                print("[PASS] Scientific revision 4 to 5")
                print("[PASS] Both metadata locks preserved")

                print("===== HISTORICAL IMMUTABILITY =====")

                def modify_history():

                    a.getField("Result").set(a, "99.5")

                    require(
                        a.getField("Result").get(a) == "99.5",
                        "Historical test mutation not applied",
                    )

                try:
                    apply_scientific_mutation(
                        sample_a, modify_history
                    )

                except ValueError as exc:

                    require(
                        str(exc)
                        == "Historical scientific evidence changed",
                        "Unexpected historical rejection",
                    )

                else:
                    raise RuntimeError(
                        "Historical mutation accepted"
                    )

                require(
                    str(a.getResult()) == "12.5",
                    "Historical result rollback failed",
                )

                require(
                    read_ledger(sample_a) == updated,
                    "Historical ledger rollback failed",
                )

                require(
                    read_ledger(sample_b) == foreign_before,
                    "Foreign ledger modified",
                )

                print("[PASS] Historical mutation rejected")
                print("[PASS] Automatic historical rollback")

                print("===== REPLACEMENT NATIVE SUBMISSION =====")

                response = native_transition(
                    "submit", analyst, "Analyst",
                    uid=retest_uid,
                )

                require(
                    not response.get("errors"),
                    "Replacement submission returned errors",
                )

                require(
                    api.get_workflow_status_of(replacement)
                    == "to_be_verified",
                    "Replacement submission failed",
                )

                require(
                    read_ledger(sample_a) == updated,
                    "Submission changed scientific evidence",
                )

                print("[PASS] Replacement submitted")
                print("[PASS] Scientific revision preserved")

                print("===== SCIENTIFIC AUTHORIZATION =====")

                from senaite.trimeta.samplefields.security.resolver import (
                    resolve_context,
                )

                login(verifier, "Verifier")

                facts = resolve_context(
                    replacement,
                    "verify",
                    "technical_verify",
                )

                for key in (
                    "authenticated",
                    "native_allowed",
                    "capabilities",
                    "scope_allowed",
                    "state_allowed",
                ):
                    print("{}: {!r}".format(key, facts.get(key)))

                require(
                    facts.get("authenticated")
                    and facts.get("native_allowed")
                    and facts.get("capabilities")
                    and facts.get("scope_allowed")
                    and facts.get("state_allowed"),
                    "Replacement scientific verification not authorized",
                )

                historical_facts = resolve_context(
                    a,
                    "verify",
                    "technical_verify",
                )

                require(
                    not historical_facts.get("state_allowed"),
                    "Historical analysis verification accepted",
                )

                require(
                    read_ledger(sample_a) == updated,
                    "Authorization modified scientific evidence",
                )

                print("[PASS] Active analysis eligible for verification")
                print("[PASS] Historical analysis excluded")
                print("[PASS] Authorization preserved scientific evidence")

                print("===== SUCCESSIVE REPLACEMENT CONTROL =====")

                before_retry = read_ledger(sample_a)
                scope_before = lineage_fingerprint(
                    resolve_sample_analyses(sample_a)
                )

                if next_action != action:
                    try:
                        native_transition(next_action, labmanager, "LabManager",
                                          uid=retest_uid)
                    except Unauthorized as exc:
                        require(str(exc) == "Mixed replacement chain not qualified",
                                "Unexpected mixed chain refusal")
                    else:
                        raise RuntimeError("Mixed replacement accepted")
                    require(read_ledger(sample_a) == before_retry and
                            lineage_fingerprint(resolve_sample_analyses(sample_a)) == scope_before
                            and api.get_workflow_status_of(replacement) == "to_be_verified"
                            and read_ledger(sample_b) == foreign_before,
                            "Mixed replacement changed scientific data")
                    print("[PASS] Mixed chain refused before mutation: " + action)
                    continue

                try:
                    native_transition(next_action, labmanager, "LabManager",
                                      fail_after=True, uid=retest_uid)
                except RuntimeError as exc:
                    require(str(exc) == "Injected replacement failure",
                            "Unexpected successive replacement error")
                else:
                    raise RuntimeError("Injected failure accepted")
                require(read_ledger(sample_a) == before_retry and
                        lineage_fingerprint(resolve_sample_analyses(sample_a)) == scope_before,
                        "Second replacement rollback failed")
                slot = worksheet.get_slot_position_for(replacement)
                require(slot, "First replacement missing from worksheet")
                first = replacement
                first_uid = retest_uid
                native_transition(next_action, labmanager, "LabManager", uid=first_uid)
                retest_uid = first.getRawRetest()
                replacement = api.get_object_by_uid(retest_uid)
                event = read_ledger(sample_a)["revisions"][-1]
                require(event["replacement"] == (next_action, first_uid, retest_uid)
                        and event["previous_snapshot"] == before_retry["snapshot"],
                        "Incomplete replacement trail")
                require(worksheet.get_slot_position_for(replacement) == slot,
                        "Replacement slot changed")
                # A new page request must resolve the current slot independently
                # of the earlier AJAX calls in this synthetic request.
                fresh = request.clone()
                try:
                    alsoProvides(fresh, ISenaiteTrimetaLayer)
                    listing = queryMultiAdapter((worksheet, fresh),
                                                name="analyses_classic_view")
                    require(listing.get_item_slot(retest_uid) == slot,
                            "Fresh listing cannot display replacement")
                finally:
                    fresh.close()
                    setSite(site)
                    setRequest(request)
                    setSecurityManager(admin_manager)
                active, history, links = resolve_lineage(resolve_sample_analyses(sample_a))
                require(set(links) == {(uid_a, first_uid), (first_uid, retest_uid)}
                        and len(history) == 2 and len(active) == 1,
                        "Second replacement damaged lineage")
                require(read_ledger(sample_a)["snapshot"][1] ==
                        before_retry["snapshot"][1] + 1, "Missing replacement revision")
                save_as(analyst, "Analyst", {retest_uid: {"Result": "14.5"}})
                updated = read_ledger(sample_a)
                require(set(get_metadata_locks(updated)) == {uid_a, first_uid, retest_uid},
                        "Incomplete historical metadata locks")
                require([str(item.getResult()) for item in (a, first, replacement)]
                        == ["12.5", "13.5", "14.5"], "Result history changed")
                native_transition("submit", analyst, "Analyst", uid=retest_uid)
                print("[PASS] Successive replacement, rollback and historical locks")
                from senaite.trimeta.samplefields.browser.final_approval import approval_form
                from senaite.trimeta.samplefields.security.guards import WorkflowGuard
                from senaite.trimeta.samplefields.security.ledger import current_approval

                native_transition("verify", verifier, "Verifier", uid=retest_uid)
                require(api.get_workflow_status_of(replacement) == "verified",
                        "Replacement verification failed")
                require(api.get_workflow_status_of(sample_a) == "verified",
                        "Sample verification incomplete")
                events = read_ledger(sample_a)["technical_verifications"]
                require(len(events) == 1 and events[0]["analysis_uid"] == retest_uid
                        and events[0]["actor_id"] == verifier.getId(),
                        "Incorrect verifier or analysis")
                login(labmanager, "LabManager")
                require(approval_form(sample_a) is None,
                        "Replacement contributor can approve")
                login(independent, "LabManager")
                decision = approval_form(sample_a)
                require(decision, "Independent approval unavailable")
                view = queryMultiAdapter((sample_a, request), name="trimeta-final-approval")
                prepare_request({}, csrf=decision["token"])
                for key in ("uid", "revision", "fingerprint"):
                    request.form[key] = decision[key]
                view()
                require(current_approval(sample_a)["snapshot"] == updated["snapshot"],
                        "Wrong replacement revision approved")
                login(publisher, "Publisher")
                guard = WorkflowGuard(sample_a, resolve_context)
                require(guard.guard("publish"), "Approved replacement not recognized")
                require(read_ledger(sample_b) == foreign_before,
                        "Verification changed another sample")
                for target in (a, first, replacement):
                    drift = transaction.savepoint(optimistic=True)
                    try:
                        target.getField("Result").set(target, "99.7")
                        require(not guard.guard("publish"), "Changed result accepted")
                    finally:
                        drift.rollback()
                require(guard.guard("publish"), "Rollback lost approved lineage")
                print("[PASS] Independent verification and approval for " + action + " / " + next_action)


                login(analyst, "Analyst")

                print("[PASS] Foreign sample preserved")

            finally:
                setSecurityManager(admin_manager)



        except Exception as exc:

            failures.append(action)
            print("[FAIL] {}: {}".format(action, exc))

        finally:
            checkpoint.rollback()

        require(
            read_ledger(sample_a) == ledger_before,
            "Scientific rollback failed",
        )

        require(
            api.get_workflow_status_of(a) == "to_be_verified",
            "Workflow rollback failed",
        )

        print("[PASS] Initial submitted state restored")

    require(
        not failures,
        "Unqualified transitions: {}".format(failures),
    )


finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary methods and fixtures aborted")

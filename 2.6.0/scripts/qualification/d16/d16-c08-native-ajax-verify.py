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

    from senaite.trimeta.samplefields.qualitydata.extender import (
        get_all_fields, INSTRUMENT_CHECKS,
    )
    quality_names = [field.getName() for field in get_all_fields()]
    require(len(set(quality_names)) == 41, "Unexpected QA schema")
    inspected, other = samples
    for name in quality_names:
        field = inspected.getField(name)
        require(field is not None and not field.required,
                "Missing or mandatory QA field at reception")
    checks = ["HPLCBlankCheck", "SolventConformity"]
    checks.extend(prefix + "Conformity" for prefix, label in INSTRUMENT_CHECKS)
    require(len(set(checks)) == 10, "Missing conformity check")
    before_quality = tuple(read_ledger(item) for item in samples)
    point = transaction.savepoint(optimistic=True)
    try:
        for name in checks:
            field = inspected.getField(name)
            foreign = other.getField(name).get(other)
            for code in ("OK", "NOK"):
                field.set(inspected, code)
                require(field.get(inspected) == code, "QA round trip failed")
                require(other.getField(name).get(other) == foreign,
                        "QA field leaked across samples")
        require(tuple(read_ledger(item) for item in samples) == before_quality,
                "A QA field write created a scientific decision")
    finally:
        point.rollback()
    require(all(not inspected.getField(name).get(inspected) for name in checks),
            "QA rollback did not restore empty checks")
    print("[PASS] 41 optional QA fields and 10 isolated OK/NOK checks")

    for sample in samples:
        receive_sample(sample)

    def verify_excel():
        from io import BytesIO
        from openpyxl import load_workbook
        from plone.protect import createToken
        from senaite.trimeta.samplefields.browser.sample_excel import (
            export_samples, import_samples, Invalid, read_book, write_book)
        from senaite.trimeta.samplefields.browser.sampleheader import (
            TrimetaSampleHeaderViewlet)

        first = samples[0]
        ids = [s.getId() for s in samples]
        endpoint = queryMultiAdapter((first, request), name="trimeta-sample-excel")
        header = TrimetaSampleHeaderViewlet(first, request, endpoint, None)
        markup = header.render()
        require("trimeta-sample-excel" in markup and
                markup.count('id="trimeta-excel-jump"') == 1 and
                'aria-controls="trimeta-import-samples"' in markup,
                "Missing Excel controls")
        request.set("REQUEST_METHOD", "POST")
        request.form.update(task="export", samples=ids[1], _authenticator=createToken())
        request.set("REQUEST_METHOD", "GET")
        try:
            endpoint()
        except Unauthorized:
            pass
        else:
            raise AssertionError("GET accepted")
        request.set("REQUEST_METHOD", "POST")
        data = endpoint()
        selected = queryMultiAdapter((site, request), name="trimeta-selected-samples")
        selection = " ".join(s.UID() for s in samples)
        request.form.update(selection=selection)
        book = read_book(selected())
        require([r[1] for r in book[2:]] == sorted(selection.split()), "Wrong selection")
        book[2][book[0].index("Origin")] = "Fictif"
        payload = write_book(book, [[], []])
        request.form.update(task="import", selection=book[2][1], workbook=BytesIO(payload))
        selected()
        require(import_samples(first, request, data) == 0, "Partial selection accepted")
        trial = transaction.savepoint(optimistic=True)
        try:
            request.form.update(selection=selection, workbook=BytesIO(payload))
            selected()
            target = api.get_object_by_uid(str(book[2][1]))
            require(target.getField("Origin").get(target) == "Fictif", "Selection upload")
        finally:
            trial.rollback()
        request.form.update(task="export")
        print("[PASS] XLSX selection match and missing row rejection")
        rows = read_book(data)
        require(import_samples(first, request, data) == 0, "Not idempotent")
        require(len(rows[0]) >= 95, "Incomplete sample template")
        index = rows[0].index
        excel = load_workbook(BytesIO(data))
        ws = excel.active
        require(ws.cell(3, index("Client")+1).protection.locked and
                not ws.cell(3, index("NokRemarks")+1).protection.locked,
                "Wrong Excel protection")

        def reject(payload):
            try:
                import_samples(first, request, payload)
            except Invalid:
                return
            raise AssertionError("Invalid Excel accepted")

        ws.cell(4, index("NokRemarks")+1).value = "=1+1"
        bad = BytesIO()
        excel.save(bad)
        reject(bad.getvalue())
        reject(b"not a workbook")
        rows[1][3] = "Bad header"
        reject(write_book(rows, [[], []]))
        rows = read_book(data)
        rows[2][index("ClientSampleID")] = u"0012"
        for name, value in (("Client", ""), ("SampleType", "changed"),
                            ("UID", "wrong"), ("FinalValidator", "forbidden"),
                            ("SolventConformity", "maybe"),
                            ("TransmissionDate", "2026-02-30"),
                            ("ReceptionWeight", "1,234"),
                            ("TechnicalValidator", first.UID())):
            old = rows[3][index(name)]
            rows[3][index(name)] = value
            reject(write_book(rows, [[], []]))
            rows[3][index(name)] = old
        reject(write_book(rows[:3], [[]]))
        reject(write_book(rows[:3]+[rows[2]], [[], []]))
        require(read_book(export_samples(first, request, ids))[1:] == read_book(data)[1:]
                and import_samples(first, request, data) == 0,
                "Rejected batch wrote data")
        rows[2][index("SampleCode")] = "FICTIF-0001"
        rows[3][index("SampleCode")] = "FICTIF-0001"
        reject(write_book(rows, [[], []]))
        rows[3][index("SampleCode")] = "FICTIF-0002"
        print("[PASS] XLSX locks, formula, invalid cells and incomplete batch")

        for name, value in (("Priority", "2"), ("DateSampled", "2026-12-14 14:30"),
                            ("CCEmails", "example@example.invalid"),
                            ("CodeArticle", "V-GNN"), ("Composite", "1"),
                            ("PackagingCondition", "Sachet zip")):
            rows[2][index(name)] = value
        folder = site.unrestrictedTraverse("setup/labcontacts", None)
        if folder is None:
            folder = site.unrestrictedTraverse("bika_setup/bika_labcontacts")
        actor = api.create(folder, "LabContact", title="Excel D16")
        actor.reindexObject()
        rows[3][index("TechnicalValidator")] = actor.UID()
        rows[2][index("AnalysisPreparer")] = actor.UID()
        rows[3][index("SolventConformity")] = "NOK"
        rows[3][index("TransmissionDate")] = "2026-12-15"
        rows[3][index("ReceptionWeight")] = "13,56"
        rows[3][index("NokRemarks")] = u"Fictif \u00e9"
        from senaite.trimeta.samplefields.browser import sample_excel
        original = sample_excel.IDataManager
        def fail_second(obj):
            if obj.UID() == samples[1].UID():
                raise RuntimeError("simulated interruption")
            return original(obj)
        try:
            sample_excel.IDataManager = fail_second
            try:
                import_samples(first, request, write_book(rows, [[], []]))
            except RuntimeError as exc:
                require(str(exc) == "simulated interruption", "Unexpected fault")
            else:
                raise AssertionError("Missing interruption")
        finally:
            sample_excel.IDataManager = original
        require(read_book(export_samples(first, request, ids))[1:] == read_book(data)[1:]
                and import_samples(first, request, data) == 0,
                "Incomplete XLSX rollback")
        print("[PASS] XLSX second write interruption rolled back")
        request.form.update(task="import", workbook=BytesIO(write_book(rows, [[], []])))
        endpoint()
        actual = read_book(export_samples(first, request, ids))
        require(actual[2][index("ClientSampleID")] == "0012" and
                actor.UID() in actual[3][index("TechnicalValidator")] and
                actor.UID() in actual[2][index("AnalysisPreparer")] and
                actual[2][index("Composite")] == "1" and
                actual[3][index("SolventConformity")] == "NOK" and
                actual[3][index("NokRemarks")] == u"Fictif \u00e9" and
                actual[3][index("TransmissionDate")] == "2026-12-15" and
                actual[3][index("ReceptionWeight")] == "13.56", "XLSX readback")
        reject(data)
        actual[3][index("NokRemarks")] = ""
        require(import_samples(first, request, write_book(actual, [[], []])) == 0,
                "Blank overwrote existing value")
        print("[PASS] XLSX POST, partial two-sample import, NOK and stale model")

    point = transaction.savepoint(optimistic=True)
    old_form = request.form.copy()
    try:
        verify_excel()
    finally:
        point.rollback()
        request.form.clear()
        request.form.update(old_form)
        request.response.setStatus(200)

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

    import io
    from senaite.trimeta.samplefields.worksheet.csv_exchange import (
        COLUMNS, render_csv,
    )
    from senaite.trimeta.samplefields.worksheet.csv_preview import _rows

    def exchange(data=None, method="POST", csrf=True):
        prepare_request({}, method, createToken() if csrf else None)
        request.form["csv_action"] = "export" if data is None else "import"
        if data is not None:
            request.form["worksheet_file"] = io.BytesIO(data)
        csv_view = queryMultiAdapter((worksheet, request), name="trimeta-worksheet-csv")
        require(csv_view is not None, "Missing CSV view")
        return csv_view()

    csv_checkpoint = transaction.savepoint(optimistic=True)
    old_form = dict(request.form)
    try:
        login(analyst, "Analyst")
        from senaite.trimeta.samplefields.worksheet.csv_exchange import ExchangeControls
        from Products.Five.browser import BrowserView
        controls = ExchangeControls(worksheet, request, BrowserView(worksheet, request), None)
        html = controls.render()
        require("trimeta-worksheet-csv" in html and "_authenticator" in html,
                "Missing CSV controls for analyst")
        print("[PASS] Worksheet controls render with form authenticator")
        baseline_csv = capture()
        from senaite.trimeta.samplefields.worksheet.csv_exchange import SampleControls
        controls = SampleControls(sample_a, request, BrowserView(sample_a, request), None)
        point_name = a.getPointOfCapture()
        path = "trimeta-" + point_name + "-csv"
        require(path in controls.render(), "No sample results import control")

        def sample_exchange(obj, data=None, route=path):
            prepare_request({}, "POST", createToken())
            request.form["csv_action"] = "import" if data else "export"
            if data:
                request.form["worksheet_file"] = io.BytesIO(data)
            return queryMultiAdapter((obj, request), name=route)()

        trial = transaction.savepoint(optimistic=True)
        try:
            draft = sample_exchange(sample_a)
            cells = [list(row) for line, row in _rows(draft, ";")]
            require(len(cells) == 2 and cells[1][7] == "A-" + uid_a, "Sample scope")
            cells[1][6] = "18,75"
            payload = render_csv(cells)
            sample_exchange(sample_b, payload)
            sample_exchange(sample_a, payload, "trimeta-" + (
                "lab" if point_name == "field" else "field") + "-csv")
            exchange(payload)
            require(capture() == baseline_csv, "Foreign scope accepted")
            sample_exchange(sample_a, payload)
            require(Decimal(str(a.getResult())) == Decimal("18.75"), "Sample draft")
            saved = capture()
            sample_exchange(sample_a, payload)
            require(capture() == saved, "Sample replay")
            print("[PASS] Sample import, wrong table, worksheet, foreign sample and replay")
        finally:
            trial.rollback()
        require(capture() == baseline_csv, "Sample test isolation")
        from senaite.trimeta.samplefields.browser.sample_book import read_book, write_book

        def analyses_xlsx(data=None):
            prepare_request({}, "POST", createToken())
            request.form.update(format_bulk="xlsx", csv_action="import" if data else "export")
            if data:
                request.form["worksheet_file"] = io.BytesIO(data)
            try:
                return queryMultiAdapter((worksheet, request), name="trimeta-worksheet-csv")()
            finally:
                request.form.pop("format_bulk", None)

        trial = transaction.savepoint(optimistic=True)
        try:
            sheet = read_book(analyses_xlsx())
            index = sheet[1].index
            entry = next(r for r in sheet[2:] if r[0] == uid_a)
            meta = transaction.savepoint(optimistic=True)
            try:
                entry[index("Method")] = method_uid
                entry[index("Unit")] = "g/L"
                analyses_xlsx(write_book(sheet, [[], []]))
                require(a.getRawMethod() == method_uid and a.getUnit() == "g/L",
                        "Excel method or unit")
                print("[PASS] XLSX allowed method and unit")
            finally:
                meta.rollback()
            sheet = read_book(analyses_xlsx())
            entry = next(r for r in sheet[2:] if r[0] == uid_a)
            entry[index("Result")] = "15,25"
            bad = deepcopy(sheet)
            bad[-1][index("Analyse")] = "invalid"
            analyses_xlsx(write_book(bad, [[], []]))
            require(capture() == baseline_csv, "Changed analysis accepted")
            book = write_book(sheet, [[], []])
            analyses_xlsx(book)
            require(Decimal(str(a.getResult())) == Decimal("15.25"), "Excel draft")
            saved = capture()
            analyses_xlsx(book)
            require(capture() == saved, "Excel replay")
            print("[PASS] XLSX worksheet draft, column protection and stale file")
        finally:
            trial.rollback()
        expected_b = read_ledger(sample_b)
        exported = exchange()
        rows = [list(row) for line, row in _rows(exported, ";")]
        require(tuple(rows[0]) == COLUMNS and len(rows) == 3, "CSV structure")
        exchange(exported)
        require(capture() == baseline_csv, "Blank template changed results")
        row = next(item for item in rows if item[7] == "A-" + uid_a)
        row[6] = "12,50"
        partial = render_csv(rows)
        expect_denial(lambda: exchange(partial, csrf=False), baseline_csv)
        expect_denial(lambda: exchange(partial, method="GET"), baseline_csv)
        damaged = deepcopy(rows)
        damaged[-1][4] = "changed unit"
        exchange(render_csv(damaged))
        require(capture() == baseline_csv, "Changed context accepted")
        damaged = deepcopy(rows)
        damaged[1][-1] = "T1-invalid"
        exchange(render_csv(damaged))
        require(capture() == baseline_csv, "Invalid template proof accepted")
        print("[PASS] CSV blank, wrong unit, invalid template, method and CSRF")
        exchange(partial)
        require(Decimal(str(a.getResult())) == Decimal("12.5"), "Partial CSV failed")
        require(api.get_workflow_status_of(a) == "assigned", "CSV submitted result")
        require(read_ledger(sample_b) == expected_b, "Blank CSV row changed")
        after_csv = capture()
        event = read_ledger(sample_a)["revisions"][-1]
        require(event["actor_id"] == analyst.getId()
                and event["previous_snapshot"] == baseline_csv["ledgers"][0]["snapshot"]
                and "stored_result" in dict(event["changes"])[uid_a],
                "CSV field-level change evidence missing")
        print("[PASS] CSV actor, analysis, prior revision and changed fields")
        row[6] = "98.1"
        exchange(render_csv(rows))
        require(capture() == after_csv, "Stale template accepted")
        save({"Result": "13.75"})
        require(Decimal(str(a.getResult())) == Decimal("13.75"),
                "Manual editing after import failed")
        print("[PASS] Partial CSV saved, replay refused and native edit allowed")
        login(analyst, "Analyst")
        refreshed = exchange()
        before_blank = capture()
        exchange(refreshed)
        require(capture() == before_blank, "Blank import erased existing value")
        complete = [list(r) for line, r in _rows(refreshed, ";")]
        for item in complete[1:]:
            item[6] = "14.5" if item[7] == "A-" + uid_a else "0"
        from senaite.trimeta.samplefields.worksheet import csv_exchange
        native_apply = csv_exchange.apply_ajax_save_queue

        def simulated_failure(listing, queue):
            native_apply(listing, queue)
            require(Decimal(str(a.getResult())) == Decimal("14.5"),
                    "Injected failure happened before the write")
            raise ValueError("Synthetic post-write failure")

        try:
            csv_exchange.apply_ajax_save_queue = simulated_failure
            exchange(render_csv(complete))
        finally:
            csv_exchange.apply_ajax_save_queue = native_apply
        require(capture() == before_blank, "Failed CSV left partial changes")
        print("[PASS] CSV post-write failure rolled back both samples")
        exchange(render_csv(complete))
        require(Decimal(str(a.getResult())) == Decimal("14.5")
                and Decimal(str(b.getResult())) == Decimal("0"),
                "Complete CSV failed")
        require(all(api.get_workflow_status_of(item) == "assigned"
                    for item in (a, b)), "CSV changed workflow")
        print("[PASS] Existing measurement preserved, complete CSV and zero saved")
    finally:
        csv_checkpoint.rollback()
        request.form.clear()
        request.form.update(old_form)
        setSecurityManager(admin_manager)

    # Check effective scientific permissions independently of workflow state.
    from senaite.trimeta.samplefields.security.native import read_native_facts
    from senaite.trimeta.samplefields.security.permissions import (
        VERIFY_TECHNICAL, APPROVE_FINAL, PUBLISH_COA,
    )
    controls = (VERIFY_TECHNICAL, APPROVE_FINAL, PUBLISH_COA)
    cases = (
        ("LabClerk", (False, False, False)),
        ("Analyst", (False, False, False)),
        ("Verifier", (True, False, False)),
        ("LabManager", (False, True, False)),
        ("Publisher", (False, False, True)),
        ("RegulatoryInspector", (False, False, False)),
        ("Client", (False, False, False)),
    )
    for role, expected in cases:
        principal = users.get(role) or create_user(role)
        manager = login(principal, role)
        try:
            for obj in (worksheet, sample_a, a):
                actual = tuple(bool(manager.checkPermission(perm, obj))
                               for perm in controls)
                require(actual == expected, "Incorrect role map for " + role)
            print("[PASS] Effective role " + role)
        finally:
            setSecurityManager(admin_manager)
    for excluded in ("Client", "Manager", "ClientGuest", "Site Administrator"):
        name = "d16_joint_" + uuid.uuid4().hex[:10]
        site.portal_membership.addMember(
            name, uuid.uuid4().hex, [excluded, "Verifier", "LabManager", "Publisher"], [])
        principal = site.acl_users.getUserById(name).__of__(site.acl_users)
        newSecurityManager(request, principal)
        try:
            require(excluded in getSecurityManager().getUser().getRolesInContext(a),
                    "Expected exclusion missing: " + excluded)
            for target, transition, action in (
                    (a, "verify", "technical_verify"),
                    (sample_a, None, "final_approve"),
                    (sample_a, "publish", "publish")):
                facts = read_native_facts(getSecurityManager(), target, action, transition)
                require(not facts["capabilities"], "Excluded combined role accepted")
        finally:
            setSecurityManager(admin_manager)
        print("[PASS] Combined role excluded: " + excluded)

    # Native quality controls are separate from client results.
    qc_point = transaction.savepoint(optimistic=True)
    try:
        qc_before = capture()
        source_slot = worksheet.get_slot_position_for(a)
        duplicate = worksheet.add_duplicate_analysis(a, 3)
        require(duplicate is not None and
                api.get_uid(duplicate.getAnalysis()) == uid_a and
                worksheet.get_slot_position_for(duplicate) != source_slot,
                "Invalid duplicate source or position")
        print("[PASS] Duplicate linked to original in separate slot")
        supplier = api.create(site.setup.suppliers, "Supplier", Name="Synthetic QC supplier")
        reference = api.create(
            supplier, "ReferenceSample", title="Synthetic QC",
            ExpiryDate=DateTime() + 30,
            ReferenceResults=[dict(uid=api.get_uid(service), result="10",
                                   min="9", max="11")])
        require(reference.isValid(), "Invalid reference fixture")
        control = worksheet.add_reference_analysis(reference, service, 4)
        require(control is not None and
                api.get_uid(control.getSample()) == api.get_uid(reference),
                "Invalid reference association")
        print("[PASS] Native synthetic reference attached")
        login(analyst, "Analyst")
        listing = resolve(worksheet, "analyses_classic_view")
        from senaite.trimeta.samplefields.security.ajax import apply_ajax_save_queue
        for quality in (duplicate, control):
            try:
                apply_ajax_save_queue(listing, {
                    uid_a: {"Result": "19.75"},
                    api.get_uid(quality): {"Result": "11"},
                })
            except (ValueError, Unauthorized):
                pass
            else:
                raise RuntimeError("Routine and quality writes were mixed")
            require(capture() == qc_before, "QC changed a routine analysis")
            require(not quality.getResult(), "QC was modified")
        print("[PASS] Both mixed QC batches refused atomically")
        from senaite.trimeta.samplefields.worksheet.quality_view import (
            WorksheetQuality, visible_checks)
        from senaite.trimeta.samplefields.worksheet.quality import evaluate
        setSecurityManager(admin_manager)
        a.setResult("10")
        a.setDuplicateVariation("5")
        duplicate.setResult("10.5")
        control.setResult("9")
        require(evaluate(duplicate, a) == "ok" and evaluate(control, reference) == "ok",
                "Inclusive native thresholds not respected")
        duplicate.setResult("10.6")
        control.setResult("12")
        require(evaluate(duplicate, a) == "nok" and evaluate(control, reference) == "nok",
                "Native tolerance violation missed")
        login(analyst, "Analyst")
        quality = WorksheetQuality(worksheet, request, BrowserView(worksheet, request), None)
        require(quality.render().count("NOK") == 2, "Worksheet quality alerts missing")
        login(users["Client"], "Client")
        require(not visible_checks(worksheet, getSecurityManager()),
                "External quality details exposed")
        setSecurityManager(admin_manager)
        reference.setReferenceResults([])
        require(evaluate(control, reference) == "missing", "Missing limits not identified")
        print("[PASS] QC native limits, alerts, external exclusion and missing limits")
    finally:
        setSecurityManager(admin_manager)
        qc_point.rollback()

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

    def native_transition(action, user, role):

        login(user, role)

        try:
            prepare_request(
                {},
                method="POST",
                csrf=createToken(),
            )

            request.set("BODY", json.dumps({
                "uids": [uid_a],
                "transition": action,
                "chained_uids": [uid_a],
            }))

            listing = resolve(
                worksheet,
                "analyses_classic_view",
            )

            listing.publishTraverse(request, "do_action_for")

            return json.loads(listing())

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

    print("===== NATIVE AJAX VERIFY =====")

    remaining = a.getNumberOfRemainingVerifications()

    print("Remaining verifications: {}".format(remaining))

    require(
        remaining == 1,
        "Fixture requires multiple verification steps",
    )

    response = native_transition(
        "verify", verifier, "Verifier"
    )

    print("Transition errors: {!r}".format(response.get("errors")))
    print("Final state: {}".format(api.get_workflow_status_of(a)))

    require(
        api.get_workflow_status_of(a) == "verified",
        "Native verification failed",
    )

    require(
        IVerified.providedBy(a),
        "Native verified marker missing",
    )

    require(
        str(a.getResult()) == "12.5",
        "Scientific result modified",
    )

    require(
        read_ledger(sample_a)["snapshot"]
        == ledger_before["snapshot"],
        "Unexpected scientific revision",
    )

    require(
        protected_scientific_snapshot(sample_a)[2]
        == ledger_before["snapshot"][2],
        "Scientific fingerprint mismatch",
    )

    require(
        read_ledger(sample_b) == foreign_before
        and api.get_workflow_status_of(b) == foreign_state,
        "Foreign sample modified",
    )

    print("[PASS] Native Verifier transition")
    print("[PASS] Verified marker confirmed")
    print("[PASS] Scientific result preserved")
    print("[PASS] Scientific revision preserved")
    print("[PASS] Foreign sample preserved")
    events = read_ledger(sample_a).get("technical_verifications", ())
    require(len(events) == 1, "Expected exactly one verification")
    require(events[0]["actor_id"] == verifier.getId()
            and events[0]["analysis_uid"] == uid_a
            and events[0]["snapshot"] == ledger_before["snapshot"],
            "Incorrect verification evidence")
    print("[PASS] Technical evidence matches verifier, analysis and revision")
    print("[PASS] Native AJAX verification qualified")

    from senaite.trimeta.samplefields.browser.final_approval import approval_form
    from senaite.trimeta.samplefields.security.ledger import current_approval
    publisher = create_user("Publisher")
    manager_user = create_user("LabManager")

    def require_publication_denied(transition):
        state = api.get_workflow_status_of(sample_a)
        before = read_ledger(sample_a)
        try:
            site.portal_workflow.doActionFor(sample_a, transition)
        except Unauthorized:
            pass
        else:
            raise RuntimeError("Unexpected publication")
        require(api.get_workflow_status_of(sample_a) == state
                and read_ledger(sample_a) == before,
                "Denied workflow changed the sample")

    login(publisher, "Publisher")
    require_publication_denied("publish")
    print("[PASS] Native publication denied before final approval")
    login(verifier, "Verifier")
    require(approval_form(sample_a) is None, "Verifier can approve")
    login(manager_user, "LabManager")
    decision = approval_form(sample_a)
    require(decision, "Lab manager cannot approve")
    view = queryMultiAdapter((sample_a, request), name="trimeta-final-approval")
    require(view is not None, "Missing approval view")
    for key in ("uid", "revision", "fingerprint"):
        request.form[key] = decision[key]

    def deny_approval():
        try:
            view()
        except (Unauthorized, Forbidden):
            return
        raise RuntimeError("Unexpected approval")

    login(verifier, "Verifier")
    prepare_request({}, csrf=createToken())
    deny_approval()
    login(manager_user, "LabManager")
    prepare_request({}, method="GET", csrf=createToken())
    deny_approval()
    prepare_request({})
    deny_approval()
    prepare_request({})
    request.form["_authenticator"] = decision["token"]
    request.form["revision"] = "0"
    deny_approval()
    request.form["revision"] = decision["revision"]
    require(current_approval(sample_a) is None, "Invalid approval persisted")
    view()
    evidence = current_approval(sample_a)
    require(evidence["actor_id"] == manager_user.getId()
            and evidence["snapshot"] == ledger_before["snapshot"]
            and evidence["technical_verifiers"] == (verifier.getId(),),
            "Invalid approval evidence")
    deny_approval()
    require(current_approval(sample_a) == evidence, "Duplicate approval")
    require(api.get_workflow_status_of(sample_a) == "verified",
            "Approval published the sample")
    print("[PASS] Native final approval and denied requests")
    login(publisher, "Publisher")
    from senaite.trimeta.samplefields.security.guards import WorkflowGuard
    from senaite.trimeta.samplefields.security.resolver import resolve_context
    require(WorkflowGuard(sample_a, resolve_context).guard("publish"),
            "Publisher cannot use the approved revision")
    print("[PASS] Publisher policy recognizes the exact approved revision")
    for transition in ("publish", "republish"):
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            # Simulate scientific drift in the synthetic fixture only.
            a.getField("Result").set(a, "99.7")
            require(str(a.getResult()) != "12.5", "No scientific drift")
            require_publication_denied(transition)
        finally:
            checkpoint.rollback()
        require(str(a.getResult()) == "12.5", "Rollback failed")
        require(WorkflowGuard(sample_a, resolve_context).guard(transition),
                "Original approved revision no longer eligible")
        site.portal_workflow.doActionFor(sample_a, transition)
        require(api.get_workflow_status_of(sample_a) == "published",
                "Unexpected publication state")
        require(current_approval(sample_a) == evidence,
                "Publication altered the decision")
        require(read_ledger(sample_b) == foreign_before,
                "Publication altered a different sample")
        print("[PASS] Native " + transition + " and refusal after drift")


finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary methods and fixtures aborted")

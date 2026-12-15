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



    from decimal import Decimal

    from bika.lims.utils.analysisrequest import (
        create_analysisrequest,
        receive_sample,
    )

    from senaite.trimeta.samplefields.defaults import (
        setup_dynamic_calculation,
    )

    from senaite.trimeta.samplefields.browser import (
        repetitions as repetitions_view,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        collect_calculation,
    )

    site.setupCurrentSkin(request)

    original_ledger = read_ledger(primary)

    print("===== CREATE REPETITIONS FIXTURE =====")

    calculation = setup_dynamic_calculation(site)

    require(
        calculation is not None,
        "Dynamic calculation unavailable",
    )

    calculation_before = collect_calculation(calculation)

    record = make_record()

    record.pop("NumSamples", None)

    service = api.get_object(record["Analyses"][0])

    service.setCalculation(calculation)
    service.reindexObject()

    sample = create_analysisrequest(
        client,
        request,
        record,
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 1,
        "Unexpected scientific scope",
    )

    analysis = analyses[0]

    initial = read_ledger(sample)

    require(
        initial is not None,
        "Missing initial scientific ledger",
    )

    require(
        initial["snapshot"][2] ==
        protected_scientific_snapshot(sample)[2],
        "Initial scientific fingerprint mismatch",
    )

    require(
        repetitions_view.can_edit(analysis, request),
        "Native repetitions permissions not granted",
    )

    view = repetitions_view.RepetitionsView(
        analysis,
        request,
    )

    print("[PASS] Native repetitions fixture created")
    print("[PASS] Initial scientific evidence valid")
    print("[PASS] Native edit permissions confirmed")




    from plone.protect.authenticator import createToken
    from senaite.trimeta.samplefields import analysts
    from senaite.trimeta.samplefields.browser import analyst as module

    contacts = analysts.eligible_analysts()

    if not contacts:
        from uuid import uuid4

        username = "d16_analyst_" + uuid4().hex[:8]

        site.portal_membership.addMember(
            username,
            uuid4().hex,
            ["Analyst"],
            [],
        )

        folder = None

        for path in (
            "setup/labcontacts",
            "bika_setup/bika_labcontacts",
        ):
            folder = site.unrestrictedTraverse(path, None)

            if folder is not None:
                break

        require(folder is not None, "LabContact folder unavailable")

        contact = api.create(
            folder,
            "LabContact",
            title="D16 Qualification Analyst",
        )

        contact.setUsername(username)
        contact.reindexObject()

        contacts = analysts.eligible_analysts()

    require(bool(contacts), "No eligible analyst")

    field = analysis.getField(analysts.FIELD)
    selected = api.get_uid(contacts[0])

    require(not field.getRaw(analysis), "Unexpected initial assignment")
    require(analysts.can_assign(analysis), "Assignment forbidden")

    baseline = read_ledger(sample)
    native_analyst = analysis.getAnalyst()

    request.set("REQUEST_METHOD", "POST")

    from io import BytesIO
    from plone.protect import createToken
    from senaite.trimeta.samplefields.browser.sample_book import read_book, write_book

    def exchange_columns(data=None):
        request.set("REQUEST_METHOD", "POST")
        request.form.update(format_bulk="xlsx", _authenticator=createToken(),
                            csv_action="import" if data else "export")
        if data:
            request.form["worksheet_file"] = BytesIO(data)
        endpoint = queryMultiAdapter((sample, request),
                                     name="trimeta-" + analysis.getPointOfCapture() + "-csv")
        return endpoint()

    trial = transaction.savepoint(optimistic=True)
    previous_form = request.form.copy()
    try:
        grid = read_book(exchange_columns())
        index = grid[1].index
        grid[2][index("ContactUID")] = "0" * 32
        exchange_columns(write_book(grid, [[]]))
        require(not field.getRaw(analysis), "Invalid contact accepted")
        grid[2][index("ContactUID")] = selected
        grid[2][index("Mesure.R1")] = "12"
        from senaite.trimeta.samplefields.worksheet import analysis_book
        original_apply = analysis_book.apply_ajax_save_queue
        observed = []

        def stop_after_contact(listing, queue):
            observed.append(field.getRaw(analysis))
            raise ValueError("Simulated batch interruption")
        try:
            analysis_book.apply_ajax_save_queue = stop_after_contact
            exchange_columns(write_book(grid, [[]]))
        finally:
            analysis_book.apply_ajax_save_queue = original_apply
        require(observed == [selected] and not field.getRaw(analysis),
                "Partial XLSX contact write")
        require(read_ledger(sample) == baseline, "XLSX rollback changed ledger")
        print("[PASS] XLSX contact rolled back on subsequent measurement failure")
        grid = read_book(exchange_columns())
        grid[2][index("ContactUID")] = selected
        exchange_columns(write_book(grid, [[]]))
        require(field.getRaw(analysis) == selected, "Valid contact rejected")
        require(analysis.getAnalyst() == native_analyst, "Workflow user changed")
        print("[PASS] XLSX contact validation and native analyst preserved")
    finally:
        trial.rollback()
        request.form.clear()
        request.form.update(previous_form)
        request.response.setStatus(200)

    def assign(value, token):
        request.form.clear()
        request.form.update({
            "_authenticator": createToken(),
            "trimeta_inline": "1",
            "lab_analyst": value,
            "revision": token,
        })

        endpoint = queryMultiAdapter(
            (analysis, request),
            name="trimeta-assign-analyst",
        )

        require(endpoint is not None, "Missing assignment endpoint")

        return json.loads(endpoint())

    def verify_integrity():
        require(read_ledger(sample) == baseline,
                "Scientific ledger modified")
        require(
            protected_scientific_snapshot(sample)[2]
            == baseline["snapshot"][2],
            "Scientific fingerprint modified",
        )
        require(analysis.getAnalyst() == native_analyst,
                "Native workflow analyst modified")

    token = analysts.revision(analysis)

    print("===== A: ASSIGNMENT =====")

    payload = assign(selected, token)

    require(payload["saved"] is True, repr(payload))
    require(field.getRaw(analysis) == selected,
            "Assignment not persisted")

    verify_integrity()
    print("[PASS] Analyst assignment")

    print("===== B: STALE REVISION =====")

    payload = assign("", token)

    require(payload["saved"] is False, "Stale revision accepted")
    require(field.getRaw(analysis) == selected,
            "Assignment modified by stale revision")

    verify_integrity()
    print("[PASS] Stale revision refused")

    print("===== C: INVALID CONTACT =====")

    payload = assign("0" * 32, analysts.revision(analysis))

    require(payload["saved"] is False, "Invalid contact accepted")
    require(field.getRaw(analysis) == selected,
            "Invalid contact modified assignment")

    verify_integrity()
    print("[PASS] Invalid contact refused")

    print("===== D: LATE FAILURE =====")

    original_notify = module.notify

    def fail_notify(event):
        raise RuntimeError("Injected assignment failure")

    module.notify = fail_notify

    try:
        payload = assign("", analysts.revision(analysis))
        require(payload["saved"] is False,
                "Failed assignment confirmed")
    finally:
        module.notify = original_notify

    require(field.getRaw(analysis) == selected,
            "Assignment rollback failed")

    verify_integrity()
    print("[PASS] Assignment rollback")

    print("===== E: DESELECTION =====")

    payload = assign("", analysts.revision(analysis))

    require(payload["saved"] is True, repr(payload))
    require(not field.getRaw(analysis), "Deselection failed")

    verify_integrity()

    print("[PASS] Analyst deselection")
    print("[PASS] Native workflow analyst preserved")
    print("[PASS] Scientific fingerprint and ledger preserved")
    print("[PASS] Analyst endpoint qualification completed")


finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C07 qualification data aborted")

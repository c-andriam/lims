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


    from senaite.trimeta.samplefields.security.ajax import (
        fixed_interim_keys,
        apply_ajax_save_queue,
    )

    request.form["revision"] = repetitions_view.revision(analysis)
    view.values = ["12", "15", "18"]
    view.save()

    require(
        fixed_interim_keys(analysis) == frozenset(["R1", "R2", "R3"]),
        "Dynamic keys not recognized",
    )

    print("[PASS] Three dynamic repetitions recognized")

    listing = queryMultiAdapter(
        (sample, request), name="table_lab_analyses"
    )

    require(listing is not None, "Missing native listing")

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
        grid[2][index("Result")] = "99"
        exchange_columns(write_book(grid, [[]]))
        require(Decimal(str(analysis.getResult())) == Decimal("15"), "Calculated edit")
        grid = read_book(exchange_columns())
        grid[2][index("Mesure.R3")] = "21"
        exchange_columns(write_book(grid, [[]]))
        require(Decimal(str(analysis.getResult())) == Decimal("16"), "Excel mean")
        print("[PASS] XLSX repetition recalculation and calculated result lock")
    finally:
        trial.rollback()
        request.form.clear()
        request.form.update(previous_form)
        request.response.setStatus(200)

    uid = api.get_uid(analysis)
    before = read_ledger(sample)

    apply_ajax_save_queue(listing, {uid: {"R3": "21"}})

    after = read_ledger(sample)

    require(
        Decimal(str(analysis.getResult())) == Decimal("16"),
        "Incorrect dynamic mean",
    )

    require(
        after["snapshot"][1] == before["snapshot"][1] + 1,
        "Missing scientific revision",
    )

    print("[PASS] Dynamic AJAX mean = 16")
    print("[PASS] Scientific revision advanced")

    apply_ajax_save_queue(listing, {uid: {"R3": ""}})

    require(
        analysis.getResult() in (None, ""),
        "Incomplete mean not cleared",
    )

    print("[PASS] Incomplete measurement clears result")

    apply_ajax_save_queue(listing, {uid: {"R3": "0"}})

    require(
        Decimal(str(analysis.getResult())) == Decimal("9"),
        "Zero measurement mishandled",
    )

    print("[PASS] Zero measurement accepted")

    before = read_ledger(sample)

    try:
        apply_ajax_save_queue(listing, {uid: {"R4": "25"}})
    except ValueError as exc:
        require(
            "Unqualified scientific field: R4" in str(exc),
            "Unexpected rejection: {}".format(exc),
        )
        print("[PASS] Unknown repetition refused")
    else:
        raise RuntimeError("Unknown repetition accepted")

    require(read_ledger(sample) == before, "Ledger changed on rejection")

    require(
        protected_scientific_snapshot(sample)[2] == before["snapshot"][2],
        "Scientific fingerprint mismatch",
    )

    require(
        collect_calculation(calculation) == calculation_before,
        "Shared calculation modified",
    )

    print("[PASS] Scientific integrity preserved")
    print("[PASS] Dynamic repetitions qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C07 qualification data aborted")

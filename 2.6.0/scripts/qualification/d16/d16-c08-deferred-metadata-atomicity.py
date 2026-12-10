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

    from senaite.app.listing.ajax import AjaxListingView

    from senaite.trimeta.samplefields.defaults import (
        get_setup_folder,
    )

    from senaite.trimeta.samplefields.security.ajax import (
        apply_ajax_save_queue,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        collect_calculation,
    )

    site.setupCurrentSkin(request)

    original_ledger = read_ledger(primary)

    print("===== CREATE SCIENTIFIC DEPENDENCY FIXTURE =====")

    record = make_record()
    record.pop("NumSamples", None)

    source_service = api.get_object(
        record["Analyses"][0]
    )

    service_folder = get_setup_folder(
        site, "analysisservices"
    )

    calculation_folder = get_setup_folder(
        site, "calculations"
    )

    require(
        service_folder is not None,
        "Missing analysis service folder",
    )

    require(
        calculation_folder is not None,
        "Missing calculation folder",
    )

    source_keyword = source_service.getKeyword()

    calculation = api.create(
        calculation_folder,
        "Calculation",
        title="D16 dependency qualification",
    )

    calculation.setFormula(
        "[{}] * 2".format(source_keyword)
    )

    calculation.reindexObject()

    print("Formula: {}".format(
        calculation.getMinifiedFormula()
    ))

    print("Native dependent services: {}".format(
        calculation.getRawDependentServices()
    ))

    require(
        api.get_uid(source_service)
        in calculation.getRawDependentServices(),
        "Native calculation dependency not resolved",
    )

    derived_service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 dependent scientific analysis",
    )

    derived_service.setKeyword("D16DEP")

    derived_service.setCategory(
        source_service.getCategory()
    )

    derived_service.setCalculation(calculation)

    derived_service.setUseDefaultCalculation(False)

    derived_service.reindexObject()

    record["Analyses"] = [
        api.get_uid(source_service),
        api.get_uid(derived_service),
    ]


    print("===== CREATE SECOND CALCULATION LEVEL =====")

    final_calculation = api.create(
        calculation_folder,
        "Calculation",
        title="D16 second dependency level",
    )

    final_calculation.setFormula("[D16DEP] + 1")
    final_calculation.reindexObject()

    final_service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 final dependent analysis",
    )

    final_service.setKeyword("D16FINAL")

    final_service.setCategory(
        source_service.getCategory()
    )

    final_service.setCalculation(final_calculation)

    final_service.setUseDefaultCalculation(False)

    final_service.reindexObject()

    record["Analyses"].append(
        api.get_uid(final_service)
    )


    print("===== CREATE BRANCHED SCIENTIFIC GRAPH =====")

    branch_calculation = api.create(
        calculation_folder,
        "Calculation",
        title="D16 branch calculation",
    )

    branch_calculation.setFormula(
        "[{}] * 3".format(source_keyword)
    )

    branch_calculation.reindexObject()

    branch_service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 branch analysis",
    )

    branch_service.setKeyword("D16BRANCH")

    branch_service.setCategory(
        source_service.getCategory()
    )

    branch_service.setCalculation(
        branch_calculation
    )

    branch_service.setUseDefaultCalculation(False)

    branch_service.reindexObject()

    final_calculation.setFormula(
        "[D16DEP] + [D16BRANCH]"
    )

    final_calculation.reindexObject()

    record["Analyses"].append(
        api.get_uid(branch_service)
    )

    independent_service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 independent deferred analysis",
    )

    independent_service.setKeyword("D16IND")
    independent_service.setCategory(source_service.getCategory())
    independent_service.reindexObject()

    record["Analyses"].append(
        api.get_uid(independent_service)
    )

    sample = create_analysisrequest(
        client, request, record
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 5,
        "Incorrect branched graph size",
    )

    by_keyword = dict(
        (item.getKeyword(), item)
        for item in analyses
    )

    a = by_keyword[source_keyword]
    b = by_keyword["D16DEP"]
    c = by_keyword["D16BRANCH"]
    d = by_keyword["D16FINAL"]

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)
    uid_c = api.get_uid(c)
    uid_d = api.get_uid(d)

    def uids(items):

        return set(
            api.get_uid(item)
            for item in items
        )

    require(
        uids(a.getDependents()) == set([uid_b, uid_c]),
        "Incorrect root dependents",
    )

    require(
        uids(d.getDependencies()) == set([uid_b, uid_c]),
        "Incorrect convergence dependencies",
    )

    require(
        uids(b.getDependents()) == set([uid_d]),
        "Incorrect first branch",
    )

    require(
        uids(c.getDependents()) == set([uid_d]),
        "Incorrect second branch",
    )

    print("[PASS] Four-analysis branched graph resolved")


    from AccessControl import Unauthorized

    from senaite.trimeta.samplefields.security.http import (
        ScientificListingMixin,
    )

    from senaite.trimeta.samplefields.security.ajax import (
        validate_dependency_scope,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        collect_analysis,
        object_uid,
    )

    from senaite.trimeta.samplefields.security.ledger import (
        get_metadata_locks,
    )

    e = by_keyword["D16IND"]
    uid_e = object_uid(e)

    objects, targets, deferred = validate_dependency_scope(analyses)

    require(deferred, "Expected deferred graph")
    require(not targets[uid_e], "Independent analysis has dependents")
    require(not e.getDependencies(), "Unexpected dependencies")
    require(e.getCalculation() is None, "Unexpected calculation")

    print("[PASS] Deferred scientific graph confirmed")

    table_name = (
        "table_field_analyses"
        if e.getPointOfCapture() == "field"
        else "table_lab_analyses"
    )

    view = queryMultiAdapter(
        (sample, request),
        name=table_name,
    )

    require(
        isinstance(view, ScientificListingMixin),
        "Incorrect scientific listing",
    )

    def capture():

        return {
            "analyses": tuple(
                collect_analysis(item)
                for item in (a, b, c, d, e)
            ),
            "ledger": read_ledger(sample),
            "calculations": tuple(
                collect_calculation(item)
                for item in (
                    calculation,
                    branch_calculation,
                    final_calculation,
                )
            ),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in (a, b, c, d, e, sample)
            ),
        }

    baseline = capture()
    checkpoint = transaction.savepoint(optimistic=True)

    method = api.create(
        site.methods,
        "Method",
        title="D16 deferred independent method",
    )

    instrument = api.create(
        site.bika_setup.bika_instruments,
        "Instrument",
        title="D16 deferred independent instrument",
    )

    now = DateTime()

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

    method_uid = api.get_uid(method)
    instrument_uid = api.get_uid(instrument)

    method.setInstruments([instrument_uid])

    independent_service.setMethods([method_uid])
    independent_service.setInstruments([instrument_uid])

    independent_service.reindexObject()
    method.reindexObject()
    instrument.reindexObject()

    require(instrument.isValid(), "Invalid native instrument")

    e.setUnitChoices([
        {"value": "mg/L"},
        {"value": "g/L"},
    ])

    def verify_revision(before):

        after = capture()

        require(
            after["ledger"]["snapshot"][1]
            == before["ledger"]["snapshot"][1] + 1,
            "Expected one scientific revision",
        )

        require(
            after["ledger"]["snapshot"][2]
            == protected_scientific_snapshot(sample)[2],
            "Scientific fingerprint mismatch",
        )

        require(
            after["calculations"] == before["calculations"],
            "Calculation definitions modified",
        )

        require(
            after["states"] == before["states"],
            "Workflow states modified",
        )

        return after

    print("===== A: DEFERRED INDEPENDENT METADATA =====")

    unit = "mg/L" if e.getUnit() != "mg/L" else "g/L"

    before = capture()

    updated, snapshots = apply_ajax_save_queue(
        view,
        {
            uid_e: {
                "Method": method_uid,
                "Instrument": instrument_uid,
                "Unit": unit,
            },
        },
    )

    require(e.getRawMethod() == method_uid, "Method not persisted")
    require(e.getRawInstrument() == instrument_uid,
            "Instrument not persisted")
    require(e.getUnit() == unit, "Unit not persisted")

    require(
        set(object_uid(item) for item in updated) == set([uid_e]),
        "Unexpected dependent update",
    )

    after = verify_revision(before)

    require(
        after["analyses"][:4] == before["analyses"][:4],
        "Calculation participants modified",
    )

    print("[PASS] Independent metadata persisted")
    print("[PASS] Deferred calculation graph preserved")

    print("===== B: MIXED SCIENTIFIC TRANSACTION =====")

    next_unit = "g/L" if unit == "mg/L" else "mg/L"

    before = capture()

    apply_ajax_save_queue(
        view,
        {
            uid_a: {"Result": "4"},
            uid_e: {"Unit": next_unit},
        },
    )

    for item, expected in zip(
        (a, b, c, d),
        ("4", "8", "12", "20"),
    ):
        require(
            Decimal(str(item.getResult())) == Decimal(expected),
            "Incorrect deferred calculation",
        )

    require(e.getUnit() == next_unit, "Independent unit not persisted")

    after = verify_revision(before)

    locks = get_metadata_locks(after["ledger"])

    require(
        set([uid_a, uid_b, uid_c, uid_d]).issubset(locks),
        "Missing calculation result locks",
    )

    require(uid_e not in locks, "Unexpected independent lock")

    print("[PASS] Deferred calculations: 4, 8, 12, 20")
    print("[PASS] Independent unit persisted atomically")
    print("[PASS] Exactly one scientific revision")

    print("===== C: CALCULATION METADATA PROTECTION =====")

    reference = capture()

    for item in (a, b, c, d):

        try:
            apply_ajax_save_queue(
                view,
                {
                    object_uid(item): {
                        "Unit": next_unit,
                    },
                },
            )
        except Unauthorized as exc:
            require(
                "Scientific metadata belongs to calculation graph"
                in str(exc),
                "Unexpected rejection: {}".format(exc),
            )
        else:
            raise RuntimeError("Calculation metadata accepted")

        require(capture() == reference, "Rejected mutation changed data")

    print("[PASS] All four calculation participants protected")


    print("===== D: COMPATIBLE REPLACEMENT FIXTURE =====")

    new_method = api.create(
        site.methods,
        "Method",
        title="D16 replacement method",
    )

    new_instrument = api.create(
        site.bika_setup.bika_instruments,
        "Instrument",
        title="D16 replacement instrument",
    )

    certificate = api.create(
        new_instrument,
        "InstrumentCertification",
        title="D16 replacement certificate",
    )

    now = DateTime()

    certificate.setInstrument(api.get_uid(new_instrument))
    certificate.setInternal(True)
    certificate.setDate(now - 1)
    certificate.setValidFrom(now - 1)
    certificate.setValidTo(now + 30)
    certificate.reindexObject()

    new_method_uid = api.get_uid(new_method)
    new_instrument_uid = api.get_uid(new_instrument)

    new_method.setInstruments([new_instrument_uid])

    independent_service.setMethods([
        method_uid,
        new_method_uid,
    ])

    independent_service.setInstruments([
        instrument_uid,
        new_instrument_uid,
    ])

    independent_service.reindexObject()
    new_method.reindexObject()
    new_instrument.reindexObject()

    require(new_instrument.isValid(), "Invalid replacement instrument")

    reference = capture()

    replacement = {
        uid_a: {"Result": "5"},
        uid_e: {
            "Method": new_method_uid,
            "Instrument": new_instrument_uid,
            "Unit": unit,
        },
    }

    print("===== E: INJECTED LATE MIXED FAILURE =====")

    original_notify = view.notify_edited
    failures = []

    def failing_notify(obj):

        require(
            e.getRawMethod() == new_method_uid,
            "Method replacement not executed",
        )

        require(
            e.getRawInstrument() == new_instrument_uid,
            "Instrument replacement not executed",
        )

        require(e.getUnit() == unit, "Unit replacement not executed")

        require(
            Decimal(str(d.getResult())) == Decimal("25"),
            "Deferred recalculation not completed",
        )

        failures.append(True)

        raise RuntimeError("Injected deferred metadata failure")

    view.notify_edited = failing_notify

    try:

        try:
            apply_ajax_save_queue(view, replacement)
        except RuntimeError as exc:
            require(
                str(exc) == "Injected deferred metadata failure",
                "Unexpected failure: {}".format(exc),
            )
        else:
            raise RuntimeError("Expected failure not triggered")

    finally:
        view.notify_edited = original_notify

    require(failures, "Late failure not reached")
    require(capture() == reference, "Mixed transaction rollback failed")

    print("[PASS] Failure injected after all writes and calculations")
    print("[PASS] All five analyses and scientific ledger restored")

    print("===== F: SUCCESSFUL ATOMIC REPLACEMENT =====")

    apply_ajax_save_queue(view, replacement)

    require(
        e.getRawMethod() == new_method_uid,
        "Method replacement failed",
    )

    require(
        e.getRawInstrument() == new_instrument_uid,
        "Instrument replacement failed",
    )

    require(e.getUnit() == unit, "Unit replacement failed")

    for item, expected in zip(
        (a, b, c, d),
        ("5", "10", "15", "25"),
    ):
        require(
            Decimal(str(item.getResult())) == Decimal(expected),
            "Incorrect deferred result",
        )

    after = verify_revision(reference)

    require(
        get_metadata_locks(after["ledger"])
        == get_metadata_locks(reference["ledger"]),
        "Unexpected metadata lock change",
    )

    print("[PASS] Compatible metadata replaced atomically")
    print("[PASS] Deferred calculations: 5, 10, 15, 25")
    print("[PASS] Exactly one scientific revision")

    print("===== G: MIXED TRANSACTION IDEMPOTENCE =====")

    apply_ajax_save_queue(view, replacement)

    require(capture() == after, "Mixed mutation not idempotent")

    print("[PASS] Mixed transaction is idempotent")

    print("===== H: COMPLETE ROLLBACK =====")

    checkpoint.rollback()

    require(capture() == baseline, "Deferred graph rollback failed")

    require(
        read_ledger(primary) == original_ledger,
        "Historical ledger modified",
    )

    print("[PASS] Original deferred graph restored")
    print("[PASS] Deferred independent metadata qualified")


finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Branched qualification fixtures aborted")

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

    independent_service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 independent scientific analysis",
    )

    independent_service.setKeyword("D16IND")
    independent_service.setCategory(source_service.getCategory())
    independent_service.reindexObject()

    record["Analyses"] = [
        api.get_uid(source_service),
        api.get_uid(derived_service),
        api.get_uid(independent_service),
    ]

    sample = create_analysisrequest(
        client,
        request,
        record,
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 3,
        "Incorrect scientific graph size",
    )

    by_keyword = dict(
        (item.getKeyword(), item)
        for item in analyses
    )

    a = by_keyword[source_keyword]
    b = by_keyword["D16DEP"]

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)

    require(
        set(api.get_uid(item) for item in b.getDependencies())
        == set([uid_a]),
        "Incorrect native dependencies",
    )

    require(
        set(api.get_uid(item) for item in a.getDependents())
        == set([uid_b]),
        "Incorrect native dependents",
    )

    initial = read_ledger(sample)

    require(
        initial is not None,
        "Missing initial scientific ledger",
    )

    fingerprint = protected_scientific_snapshot(sample)[2]

    require(
        initial["snapshot"][2] == fingerprint,
        "Incorrect initial scientific fingerprint",
    )

    calculation_before = collect_calculation(calculation)

    print("[PASS] Native dependency graph resolved")
    print("[PASS] Initial scientific evidence valid")

    from senaite.trimeta.samplefields.security.http import (
        ScientificListingMixin,
    )

    table_name = (
        "table_field_analyses"
        if by_keyword["D16IND"].getPointOfCapture() == "field"
        else "table_lab_analyses"
    )

    view = queryMultiAdapter(
        (sample, request),
        name=table_name,
    )

    require(
        isinstance(view, ScientificListingMixin),
        "Incorrect scientific listing view",
    )

    for name in (
        "get_methods_vocabulary",
        "get_instruments_vocabulary",
        "get_unit_vocabulary",
    ):
        require(
            callable(getattr(view, name, None)),
            "Missing native vocabulary: {}".format(name),
        )

    print("[PASS] Registered scientific listing resolved")
    print("[PASS] Native scientific vocabularies available")

    def capture():

        return {
            "results": (
                a.getResult(),
                b.getResult(),
            ),
            "ledger": read_ledger(sample),
            "fingerprint":
                protected_scientific_snapshot(sample)[2],
            "states": (
                api.get_workflow_status_of(a),
                api.get_workflow_status_of(b),
                api.get_workflow_status_of(sample),
            ),
            "calculation":
                collect_calculation(calculation),
        }

    baseline = capture()

    checkpoint = transaction.savepoint(
        optimistic=True
    )


    from AccessControl import Unauthorized

    def check_results(source_value, derived_value):

        require(
            Decimal(str(a.getResult()))
            == Decimal(source_value),
            "Incorrect source result",
        )

        require(
            Decimal(str(b.getResult()))
            == Decimal(derived_value),
            "Incorrect calculated result",
        )

    def check_revision(previous):

        record = read_ledger(sample)

        require(
            record["snapshot"][1]
            == previous["snapshot"][1] + 1,
            "Incorrect scientific revision",
        )

        require(
            record["snapshot"][2]
            == protected_scientific_snapshot(sample)[2],
            "Scientific fingerprint mismatch",
        )

        require(
            record["revisions"][:-1]
            == previous["revisions"],
            "Previous scientific history modified",
        )

        require(
            record["revisions"][-1]["actor_id"]
            == "d16_admin",
            "Incorrect scientific contributor",
        )

        require(
            collect_calculation(calculation)
            == calculation_before,
            "Shared calculation modified",
        )

        require(
            capture()["states"] == baseline["states"],
            "Workflow states modified",
        )


    from senaite.trimeta.samplefields.security.snapshot import (
        collect_analysis,
        object_uid,
    )

    from senaite.trimeta.samplefields.security.ledger import (
        get_metadata_locks,
    )

    c = by_keyword["D16IND"]
    uid_c = object_uid(c)

    require(c.getCalculation() is None, "Unexpected calculation")
    require(not c.getDependencies(), "Unexpected dependencies")
    require(not c.getDependents(), "Unexpected dependents")

    require(
        read_ledger(sample).get("metadata_lock_version") == 1,
        "Fixture ledger not versioned",
    )

    def capture_graph():
        return {
            "analyses": tuple(
                collect_analysis(item)
                for item in (a, b, c)
            ),
            "ledger": read_ledger(sample),
            "calculation": collect_calculation(calculation),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in (a, b, c, sample)
            ),
        }

    graph_baseline = capture_graph()

    print("===== A: INDEPENDENT SCIENTIFIC FIXTURE =====")

    method = api.create(
        site.methods,
        "Method",
        title="D16 independent method",
    )

    instrument = api.create(
        site.bika_setup.bika_instruments,
        "Instrument",
        title="D16 independent instrument",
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

    c.setUnitChoices([
        {"value": "mg/L"},
        {"value": "g/L"},
    ])

    require(
        read_ledger(sample)["snapshot"][2]
        == protected_scientific_snapshot(sample)[2],
        "Fixture scientific fingerprint changed",
    )

    print("[PASS] Real independent analysis configured")

    print("===== B: INDEPENDENT COMBINED METADATA =====")

    before = capture_graph()
    unit = "mg/L" if c.getUnit() != "mg/L" else "g/L"

    updated, snapshots = apply_ajax_save_queue(
        view,
        {
            uid_c: {
                "Method": method_uid,
                "Instrument": instrument_uid,
                "Unit": unit,
            },
        },
    )

    require(c.getRawMethod() == method_uid, "Method not persisted")
    require(c.getRawInstrument() == instrument_uid,
            "Instrument not persisted")
    require(c.getUnit() == unit, "Unit not persisted")

    require(
        set(object_uid(item) for item in updated) == set([uid_c]),
        "Unexpected analysis updated",
    )

    require(
        capture_graph()["analyses"][:2] == before["analyses"][:2],
        "Calculation graph modified",
    )

    check_revision(before["ledger"])

    print("[PASS] Independent metadata persisted")
    print("[PASS] Single scientific revision")
    print("[PASS] Source and calculated analyses preserved")

    print("===== C: PROTECT CALCULATION GRAPH =====")

    reference = capture_graph()

    for uid in (uid_a, uid_b):

        for name, value in (
            ("Unit", "g/L"),
            ("Method", method_uid),
            ("Instrument", instrument_uid),
        ):

            try:
                apply_ajax_save_queue(view, {uid: {name: value}})
            except Unauthorized as exc:
                require(
                    "Scientific metadata belongs to calculation graph"
                    in str(exc),
                    "Unexpected rejection: {}".format(exc),
                )
            else:
                raise RuntimeError("Calculation metadata mutation accepted")

            require(
                capture_graph() == reference,
                "Rejected mutation modified scientific graph",
            )

        print("[PASS] Calculation participant protected: {}".format(uid))

    print("===== D: NATIVE CALCULATION PRESERVED =====")

    before = read_ledger(sample)
    independent_before = collect_analysis(c)

    apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "4"}},
    )

    check_results("4", "8")
    check_revision(before)

    require(
        collect_analysis(c) == independent_before,
        "Independent analysis modified during calculation",
    )

    require(
        set([uid_a, uid_b]).issubset(
            get_metadata_locks(read_ledger(sample))
        ),
        "Calculation result locks missing",
    )

    print("[PASS] Native calculation remains operational")
    print("[PASS] Source and calculated results locked")

    print("===== E: INDEPENDENT METADATA AFTER CALCULATION =====")

    before = capture_graph()
    next_unit = "g/L" if unit == "mg/L" else "mg/L"

    apply_ajax_save_queue(
        view,
        {uid_c: {"Unit": next_unit}},
    )

    require(c.getUnit() == next_unit, "Independent unit not persisted")

    require(
        capture_graph()["analyses"][:2] == before["analyses"][:2],
        "Existing calculation results modified",
    )

    check_revision(before["ledger"])

    print("[PASS] Independent metadata remains editable")
    print("[PASS] Existing calculated results preserved")

    print("===== F: COMPLETE ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture_graph() == graph_baseline,
        "Scientific graph rollback failed",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Historical ledger modified",
    )

    print("[PASS] Complete scientific graph restored")
    print("[PASS] Independent metadata qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All scientific dependency fixtures aborted")

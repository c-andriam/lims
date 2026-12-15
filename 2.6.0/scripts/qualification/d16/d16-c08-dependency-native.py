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

    sample = create_analysisrequest(
        client,
        request,
        record,
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 2,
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

    view = AjaxListingView(sample, request)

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

    print("===== A: EXISTING SCOPE PROTECTION =====")

    try:

        apply_ajax_save_queue(
            view,
            {uid_a: {"Result": "12.34"}},
        )

    except ValueError as exc:

        require(
            str(exc)
            == "Calculated scientific scope not qualified",
            "Unexpected calculated scope rejection",
        )

    else:
        raise RuntimeError(
            "Unqualified calculation accepted"
        )

    require(
        capture() == baseline,
        "Rejected calculated scope modified data",
    )

    print("[PASS] Unqualified calculated scope refused")

    print("===== B: DIRECT NATIVE AJAX RECALCULATION =====")

    updated = view.set_field(
        a, "Result", "12.34"
    )

    updated_uids = set(
        api.get_uid(item)
        for item in updated
    )

    print("Source result: {}".format(a.getResult()))
    print("Derived result: {}".format(b.getResult()))
    print("Updated objects: {}".format(
        sorted(updated_uids)
    ))

    require(
        Decimal(str(a.getResult()))
        == Decimal("12.34"),
        "Incorrect source result",
    )

    require(
        Decimal(str(b.getResult()))
        == Decimal("24.68"),
        "Incorrect derived result",
    )

    require(
        updated_uids == set([uid_a, uid_b]),
        "Unexpected recalculation scope",
    )

    require(
        read_ledger(sample) == initial,
        "Unexpected native scientific ledger update",
    )

    require(
        protected_scientific_snapshot(sample)[2]
        != fingerprint,
        "Scientific fingerprint did not change",
    )

    print("[PASS] Native dependent recalculation confirmed")
    print("[PASS] Native writes require scientific tracking")

    print("===== C: SECOND NATIVE RECALCULATION =====")

    view.set_field(
        a, "Result", "15.72"
    )

    require(
        Decimal(str(b.getResult()))
        == Decimal("31.44"),
        "Dependent result not recalculated",
    )

    require(
        collect_calculation(calculation)
        == calculation_before,
        "Shared calculation unexpectedly modified",
    )

    print("[PASS] Dependent result recalculated again")
    print("[PASS] Shared calculation preserved")

    print("===== D: COMPLETE DEPENDENCY ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Dependency rollback incomplete",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history modified",
    )

    print("[PASS] Both scientific results restored")
    print("[PASS] Initial scientific fingerprint restored")
    print("[PASS] Existing scientific history preserved")
    print("[PASS] Native dependency qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All dependency fixtures aborted")

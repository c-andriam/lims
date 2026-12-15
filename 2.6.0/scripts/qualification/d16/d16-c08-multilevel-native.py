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

    sample = create_analysisrequest(
        client, request, record
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 3,
        "Incorrect multi-level graph size",
    )

    by_keyword = dict(
        (item.getKeyword(), item)
        for item in analyses
    )

    a = by_keyword[source_keyword]
    b = by_keyword["D16DEP"]
    c = by_keyword["D16FINAL"]

    uid_a = api.get_uid(a)
    uid_b = api.get_uid(b)
    uid_c = api.get_uid(c)

    def related_uids(objects):

        return set(
            api.get_uid(item)
            for item in objects
        )

    require(
        related_uids(b.getDependencies()) == set([uid_a]),
        "Invalid first dependency level",
    )

    require(
        related_uids(c.getDependencies()) == set([uid_b]),
        "Invalid second dependency level",
    )

    require(
        related_uids(a.getDependents()) == set([uid_b]),
        "Invalid first dependent level",
    )

    require(
        related_uids(b.getDependents()) == set([uid_c]),
        "Invalid second dependent level",
    )

    print("[PASS] Native three-analysis graph resolved")

    view = AjaxListingView(sample, request)

    def capture():

        return {
            "results": tuple(
                item.getResult()
                for item in (a, b, c)
            ),
            "ledger": read_ledger(sample),
            "fingerprint":
                protected_scientific_snapshot(sample)[2],
            "calculations": (
                collect_calculation(calculation),
                collect_calculation(final_calculation),
            ),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in (a, b, c, sample)
            ),
        }

    baseline = capture()

    require(
        baseline["ledger"]["snapshot"][2]
        == baseline["fingerprint"],
        "Invalid initial scientific evidence",
    )

    checkpoint = transaction.savepoint(
        optimistic=True
    )

    print("===== A: CURRENT MULTI-LEVEL PROTECTION =====")

    try:

        apply_ajax_save_queue(
            view,
            {uid_a: {"Result": "12.34"}},
        )

    except ValueError as exc:

        require(
            str(exc)
            == "Multi-level calculation not yet qualified",
            "Unexpected multi-level rejection: {}".format(exc),
        )

    else:
        raise RuntimeError(
            "Unqualified multi-level scope accepted"
        )

    require(
        capture() == baseline,
        "Rejected multi-level update changed data",
    )

    print("[PASS] Unqualified multi-level scope refused")

    print("===== B: NATIVE MULTI-LEVEL RECALCULATION =====")

    updated = view.set_field(
        a, "Result", "12.34"
    )

    values = tuple(
        Decimal(str(item.getResult()))
        for item in (a, b, c)
    )

    print("Native results: {}".format(values))

    require(
        values == (
            Decimal("12.34"),
            Decimal("24.68"),
            Decimal("25.68"),
        ),
        "Incorrect multi-level calculation",
    )

    require(
        related_uids(updated)
        == set([uid_a, uid_b, uid_c]),
        "Native calculation omitted updated objects",
    )

    require(
        read_ledger(sample) == baseline["ledger"],
        "Unexpected native ledger update",
    )

    print("[PASS] Complete native recalculation confirmed")

    print("===== C: SECOND MULTI-LEVEL RECALCULATION =====")

    view.set_field(
        a, "Result", "15.72"
    )

    require(
        tuple(
            Decimal(str(item.getResult()))
            for item in (a, b, c)
        )
        == (
            Decimal("15.72"),
            Decimal("31.44"),
            Decimal("32.44"),
        ),
        "Second multi-level calculation incorrect",
    )

    current = capture()

    require(
        current["calculations"] == baseline["calculations"],
        "Shared calculations modified",
    )

    require(
        current["states"] == baseline["states"],
        "Unexpected workflow mutation",
    )

    print("[PASS] Multi-level recalculation repeated")
    print("[PASS] Both shared calculations preserved")

    print("===== D: COMPLETE MULTI-LEVEL ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Multi-level rollback incomplete",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history modified",
    )

    print("[PASS] Three scientific results restored")
    print("[PASS] Scientific fingerprint restored")
    print("[PASS] Native multi-level qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Multi-level fixtures aborted")

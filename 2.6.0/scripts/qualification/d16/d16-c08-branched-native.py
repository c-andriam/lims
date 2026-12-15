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

    sample = create_analysisrequest(
        client, request, record
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 4,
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

    view = AjaxListingView(sample, request)

    def capture():

        return {
            "results": tuple(
                item.getResult()
                for item in (a, b, c, d)
            ),
            "ledger": read_ledger(sample),
            "fingerprint":
                protected_scientific_snapshot(sample)[2],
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
                for item in (a, b, c, d, sample)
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

    print("===== A: CURRENT BRANCHED SCOPE PROTECTION =====")

    try:

        apply_ajax_save_queue(
            view,
            {uid_a: {"Result": "12.34"}},
        )

    except ValueError as exc:

        require(
            str(exc)
            == "Branched multi-level calculation not yet qualified",
            "Unexpected rejection: {}".format(exc),
        )

    else:

        raise RuntimeError(
            "Unqualified branched graph accepted"
        )

    require(
        capture() == baseline,
        "Rejected operation modified scientific evidence",
    )

    print("[PASS] Unqualified branched scope refused")

    print("===== B: FIRST NATIVE BRANCHED RECALCULATION =====")

    def native_save(value, expected):

        updated = view.set_field(
            a, "Result", value
        )

        actual = tuple(
            item.getResult()
            for item in (a, b, c, d)
        )

        print("Native results: {!r}".format(actual))

        require(
            uids(updated)
            == set([uid_a, uid_b, uid_c, uid_d]),
            "Native recalculation scope incomplete",
        )

        for result, wanted in zip(actual, expected):

            require(
                abs(
                    Decimal(str(result))
                    - Decimal(wanted)
                ) <= Decimal("0.000000001"),
                "Incorrect branched result",
            )

        require(
            read_ledger(sample) == baseline["ledger"],
            "Unexpected native ledger modification",
        )

    native_save(
        "12.34",
        ("12.34", "24.68", "37.02", "61.70"),
    )

    print("[PASS] Both branches calculated correctly")
    print("[PASS] Convergent result calculated correctly")

    print("===== C: SECOND BRANCHED RECALCULATION =====")

    native_save(
        "15.72",
        ("15.72", "31.44", "47.16", "78.60"),
    )

    current = capture()

    require(
        current["calculations"] == baseline["calculations"],
        "Shared calculations changed",
    )

    require(
        current["states"] == baseline["states"],
        "Workflow states changed",
    )

    print("[PASS] Second branched recalculation correct")
    print("[PASS] Shared calculations preserved")

    print("===== D: COMPLETE BRANCHED ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Branched rollback incomplete",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Four scientific results restored")
    print("[PASS] Scientific fingerprint restored")
    print("[PASS] Native branched qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Branched fixtures aborted")

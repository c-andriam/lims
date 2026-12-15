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


    from copy import deepcopy

    from senaite.trimeta.samplefields.defaults import (
        build_interims,
    )

    print("===== CREATE INTERIM CALCULATION FIXTURE =====")

    fields = deepcopy(build_interims(2))

    require(
        len(fields) == 2,
        "Expected two interim definitions",
    )

    for field in fields:
        field["value"] = ""

    keywords = [
        field["keyword"]
        for field in fields
    ]

    require(
        len(set(keywords)) == 2,
        "Duplicate interim keywords",
    )

    first_key, second_key = keywords

    calculation.setInterimFields(fields)

    calculation.setFormula(
        "([{}] + [{}]) / 2.0".format(
            first_key, second_key
        )
    )

    calculation.reindexObject()

    print("Interim keywords: {!r}".format(keywords))

    print("Interim formula: {}".format(
        calculation.getMinifiedFormula()
    ))

    print("Dependent formula: {}".format(
        final_calculation.getMinifiedFormula()
    ))

    require(
        not calculation.getRawDependentServices(),
        "Unexpected external interim dependency",
    )

    sample = create_analysisrequest(
        client, request, record
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 3,
        "Incorrect interim fixture size",
    )

    by_keyword = dict(
        (item.getKeyword(), item)
        for item in analyses
    )

    a = by_keyword[source_keyword]
    b = by_keyword["D16DEP"]
    c = by_keyword["D16FINAL"]

    uid_b = api.get_uid(b)
    uid_c = api.get_uid(c)

    require(
        not b.getDependencies(),
        "Interim calculation must be independent",
    )

    require(
        set(api.get_uid(item) for item in b.getDependents())
        == set([uid_c]),
        "Missing dependent analysis",
    )

    require(
        set(api.get_uid(item) for item in c.getDependencies())
        == set([uid_b]),
        "Incorrect downstream dependency",
    )

    actual_keywords = set(
        item.get("keyword")
        for item in b.getInterimFields()
    )

    require(
        set(keywords).issubset(actual_keywords),
        "Native interim fields missing",
    )

    print("[PASS] Native interim graph resolved")

    view = AjaxListingView(sample, request)

    def interim_values():

        return dict(
            (item["keyword"], item.get("value"))
            for item in b.getInterimFields()
        )

    def capture():

        return {
            "interims": deepcopy(b.getInterimFields()),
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
        "Incorrect initial scientific evidence",
    )

    checkpoint = transaction.savepoint(
        optimistic=True
    )

    print("===== A: CURRENT INTERIM SCOPE PROTECTION =====")

    try:

        apply_ajax_save_queue(
            view,
            {uid_b: {first_key: "12"}},
        )

    except ValueError as exc:

        require(
            str(exc)
            == "Interim calculation not yet qualified",
            "Unexpected interim rejection: {}".format(exc),
        )

    else:

        raise RuntimeError(
            "Unqualified interim edit accepted"
        )

    require(
        capture() == baseline,
        "Rejected interim edit changed data",
    )

    print("[PASS] Unqualified interim scope refused")

    print("===== B: FIRST NATIVE INTERIM MEASUREMENT =====")

    updated = view.set_field(
        b, first_key, "12"
    )

    print("Interims: {!r}".format(interim_values()))
    print("Calculated B: {!r}".format(b.getResult()))
    print("Dependent C: {!r}".format(c.getResult()))

    print("Updated objects: {!r}".format(
        [api.get_uid(item) for item in updated]
    ))

    require(
        Decimal(str(interim_values()[first_key]))
        == Decimal("12"),
        "First interim measurement not saved",
    )

    print("[PASS] Native interim measurement recorded")

    print("===== C: COMPLETE BOTH INTERIM MEASUREMENTS =====")

    updated = view.set_field(
        b, second_key, "14"
    )

    print("Interims: {!r}".format(interim_values()))
    print("Calculated B: {!r}".format(b.getResult()))
    print("Dependent C: {!r}".format(c.getResult()))

    require(
        Decimal(str(b.getResult())) == Decimal("13"),
        "Incorrect interim mean",
    )

    require(
        Decimal(str(c.getResult())) == Decimal("14"),
        "Incorrect downstream calculation",
    )

    require(
        set(api.get_uid(item) for item in updated)
        == set([uid_b, uid_c]),
        "Incomplete interim update scope",
    )

    require(
        read_ledger(sample) == baseline["ledger"],
        "Unexpected native ledger modification",
    )

    require(
        protected_scientific_snapshot(sample)[2]
        != baseline["fingerprint"],
        "Interim modification did not change fingerprint",
    )

    print("[PASS] Interim mean calculated correctly")
    print("[PASS] Downstream analysis recalculated")
    print("[PASS] Native interim writes require tracking")

    print("===== D: MODIFY EXISTING INTERIM VALUE =====")

    view.set_field(
        b, first_key, "18"
    )

    require(
        Decimal(str(b.getResult())) == Decimal("16"),
        "Incorrect second interim mean",
    )

    require(
        Decimal(str(c.getResult())) == Decimal("17"),
        "Incorrect second downstream result",
    )

    require(
        capture()["calculations"]
        == baseline["calculations"],
        "Shared calculations modified",
    )

    print("[PASS] Interim recalculation correct")
    print("[PASS] Shared calculation definitions preserved")

    print("===== E: REMOVE ONE INTERIM MEASUREMENT =====")

    updated = view.set_field(
        b, second_key, ""
    )

    print("Interims after clearing: {!r}".format(
        interim_values()
    ))

    print("Calculated B after clearing: {!r}".format(
        b.getResult()
    ))

    print("Dependent C after clearing: {!r}".format(
        c.getResult()
    ))

    print("Updated objects: {!r}".format(
        [api.get_uid(item) for item in updated]
    ))

    require(
        interim_values()[second_key] in (None, ""),
        "Interim value was not cleared",
    )

    print("[PASS] Native empty interim behavior observed")

    print("===== F: COMPLETE INTERIM ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Interim rollback incomplete",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Original interim measurements restored")
    print("[PASS] Original calculated results restored")
    print("[PASS] Original fingerprint restored")
    print("[PASS] Native interim qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All interim fixtures aborted")

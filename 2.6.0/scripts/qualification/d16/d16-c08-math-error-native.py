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


    print("===== CREATE MATHEMATICAL ERROR FIXTURE =====")

    calculation.setFormula(
        "1.0 / [{}]".format(source_keyword)
    )

    calculation.reindexObject()

    sample = create_analysisrequest(
        client, request, record
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 2,
        "Incorrect calculation fixture",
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
        "Incorrect mathematical dependency",
    )

    view = AjaxListingView(sample, request)

    def capture():

        return {
            "source": a.getResult(),
            "derived": b.getResult(),
            "ledger": read_ledger(sample),
            "fingerprint":
                protected_scientific_snapshot(sample)[2],
            "calculation":
                collect_calculation(calculation),
            "states": tuple(
                api.get_workflow_status_of(item)
                for item in (a, b, sample)
            ),
        }

    initial = capture()

    print("===== A: VALID INITIAL CALCULATION =====")

    apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "2"}},
    )

    require(
        Decimal(str(b.getResult())) == Decimal("0.5"),
        "Invalid initial calculation",
    )

    valid = capture()

    require(
        valid["ledger"]["snapshot"][2]
        == valid["fingerprint"],
        "Incorrect initial scientific revision",
    )

    require(
        valid["ledger"]["snapshot"][1]
        == initial["ledger"]["snapshot"][1] + 1,
        "Initial scientific revision missing",
    )

    print("Source: {!r}".format(a.getResult()))
    print("Derived: {!r}".format(b.getResult()))

    print("[PASS] Valid scientific calculation established")

    print("===== B: NATIVE DIVISION BY ZERO =====")

    checkpoint = transaction.savepoint(
        optimistic=True
    )

    try:

        try:

            updated = view.set_field(
                a, "Result", "0"
            )

            print("Native updated UIDs: {!r}".format(
                [api.get_uid(item) for item in updated]
            ))

        except Exception as exc:

            print("Native exception type: {}".format(
                type(exc).__name__
            ))

            print("Native exception: {!r}".format(exc))

        print("Source after error: {!r}".format(
            a.getResult()
        ))

        print("Derived after error: {!r}".format(
            b.getResult()
        ))

        print("Previous derived value: {!r}".format(
            valid["derived"]
        ))

        print("Ledger unchanged: {}".format(
            read_ledger(sample) == valid["ledger"]
        ))

    finally:

        checkpoint.rollback()

    require(
        capture() == valid,
        "Native error rollback incomplete",
    )

    print("[PASS] Native error diagnostic rolled back")

    print("===== C: CURRENT SCIENTIFIC ERROR HANDLING =====")

    checkpoint = transaction.savepoint(
        optimistic=True
    )

    try:

        try:

            updated, snapshots = apply_ajax_save_queue(
                view,
                {uid_a: {"Result": "0"}},
            )

        except Exception as exc:

            print("Scientific engine: REJECTED")

            print("Exception type: {}".format(
                type(exc).__name__
            ))

            print("Exception: {!r}".format(exc))

            require(
                capture() == valid,
                "Rejected mathematical operation changed data",
            )

            print("[PASS] Rejected operation preserved evidence")

        else:

            print("Scientific engine: ACCEPTED")

            print("Source: {!r}".format(a.getResult()))
            print("Derived: {!r}".format(b.getResult()))

            print("Updated UIDs: {!r}".format(
                [api.get_uid(item) for item in updated]
            ))

            print("Scientific revision: {!r}".format(
                read_ledger(sample)["snapshot"]
            ))

            print("Fingerprint current: {}".format(
                read_ledger(sample)["snapshot"][2]
                == protected_scientific_snapshot(sample)[2]
            ))

            print(
                "[DIAGNOSTIC] Accepted mathematical error "
                "requires scientific policy review"
            )

    finally:

        checkpoint.rollback()

    require(
        capture() == valid,
        "Mathematical diagnostic rollback incomplete",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Valid scientific evidence restored")
    print("[PASS] Mathematical error diagnostic completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Mathematical error fixtures aborted")

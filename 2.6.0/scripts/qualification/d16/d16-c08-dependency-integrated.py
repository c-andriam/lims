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

    print("===== A: TRACKED NATIVE DEPENDENCY RECALCULATION =====")

    updated, snapshots = apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "12.34"}},
    )

    check_results("12.34", "24.68")

    check_revision(initial)

    require(
        len(snapshots) == 1,
        "Expected one sample revision",
    )

    require(
        set(api.get_uid(item) for item in updated)
        == set([uid_a, uid_b]),
        "Incorrect updated scientific objects",
    )

    first = capture()

    print("[PASS] Source result recorded")
    print("[PASS] Dependent result recalculated")
    print("[PASS] Both results covered by one scientific revision")
    print("[PASS] Scientific fingerprint current")
    print("[PASS] Shared calculation preserved")

    print("===== B: SECOND SCIENTIFIC RECALCULATION =====")

    apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "15.72"}},
    )

    check_results("15.72", "31.44")

    check_revision(first["ledger"])

    second = capture()

    print("[PASS] Second calculation recorded")
    print("[PASS] Scientific revision chain preserved")

    print("===== C: IDENTICAL SOURCE RESULT =====")

    apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "15.72"}},
    )

    require(
        capture() == second,
        "Identical result changed scientific evidence",
    )

    print("[PASS] Identical recalculation is idempotent")

    print("===== D: DIRECT CALCULATED RESULT CONTROL =====")

    try:

        apply_ajax_save_queue(
            view,
            {uid_b: {"Result": "99.99"}},
        )

    except Unauthorized as exc:

        require(
            str(exc)
            == "Direct calculated result editing denied",
            "Unexpected calculated result refusal",
        )

    else:
        raise RuntimeError("Calculated result overwritten")

    require(
        capture() == second,
        "Denied calculated result changed scientific data",
    )

    print("[PASS] Direct calculated result editing refused")

    print("===== E: LATE DEPENDENCY NOTIFICATION FAILURE =====")

    original_notify = view.notify_edited
    notified = []

    def failing_notify(obj):

        original_notify(obj)

        notified.append(api.get_uid(obj))

        if len(notified) == 2:
            raise RuntimeError(
                "Injected dependency notification failure"
            )

    view.notify_edited = failing_notify

    try:

        try:

            apply_ajax_save_queue(
                view,
                {uid_a: {"Result": "22.22"}},
            )

        except RuntimeError as exc:

            require(
                str(exc)
                == "Injected dependency notification failure",
                "Unexpected dependency failure",
            )

        else:
            raise RuntimeError("Late failure not detected")

    finally:
        view.notify_edited = original_notify

    require(
        set(notified) == set([uid_a, uid_b]),
        "Native notifications incomplete",
    )

    require(
        capture() == second,
        "Dependency notification rollback incomplete",
    )

    print("[PASS] Both dependent writes rolled back")
    print("[PASS] Scientific ledger preserved")

    print("===== F: UNREPORTED NATIVE MUTATION =====")

    original_set_field = view.set_field

    def incomplete_set_field(obj, name, value):

        original_set_field(obj, name, value)

        # Simulate a native operation that actually recalculates
        # the dependent result but omits it from its return value.
        return [obj]

    view.set_field = incomplete_set_field

    try:

        try:

            apply_ajax_save_queue(
                view,
                {uid_a: {"Result": "33.33"}},
            )

        except ValueError as exc:

            require(
                str(exc) == "Unreported scientific mutation",
                "Unexpected mutation rejection",
            )

        else:
            raise RuntimeError(
                "Unreported dependent mutation accepted"
            )

    finally:
        view.set_field = original_set_field

    require(
        capture() == second,
        "Unreported mutation was not fully rolled back",
    )

    print("[PASS] Unreported dependent mutation refused")
    print("[PASS] Both scientific results restored")

    print("===== G: COMPLETE SCIENTIFIC ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Initial scientific dependency state not restored",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history modified",
    )

    print("[PASS] Initial scientific results restored")
    print("[PASS] Initial scientific ledger restored")
    print("[PASS] Existing scientific history preserved")
    print("[PASS] C08.3.2 integrated dependency qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All scientific dependency fixtures aborted")

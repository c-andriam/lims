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


    import uuid

    from AccessControl import Unauthorized
    from AccessControl import getSecurityManager

    from AccessControl.SecurityManagement import (
        newSecurityManager,
        setSecurityManager,
    )

    from senaite.core.permissions import (
        EditResults,
        FieldEditAnalysisResult,
    )

    from senaite.trimeta.samplefields.security.ajax import (
        resolve_transitive_dependents,
    )

    print("===== CREATE REAL MULTI-LEVEL ANALYST =====")

    admin_manager = getSecurityManager()

    user_id = "d16_analyst_{}".format(
        uuid.uuid4().hex[:10]
    )

    site.portal_membership.addMember(
        user_id,
        uuid.uuid4().hex,
        ["Analyst"],
        [],
    )

    user = site.acl_users.getUserById(user_id)

    require(user is not None, "Missing Analyst")

    user = user.__of__(site.acl_users)

    for item in (a, b, c):
        item.setAnalyst(user_id)

    require(
        capture() == baseline,
        "Analyst assignment changed scientific evidence",
    )

    def login():

        newSecurityManager(request, user)

        manager = getSecurityManager()

        require(
            manager.getUser().getId() == user_id,
            "Incorrect effective identity",
        )

        roles = manager.getUser().getRolesInContext(a)

        require(
            "Analyst" in roles
            and "Manager" not in roles
            and "Site Administrator" not in roles,
            "Unexpected administrative privilege",
        )

        return manager

    def save(value):

        login()

        try:

            return apply_ajax_save_queue(
                view,
                {uid_a: {"Result": value}},
            )

        finally:

            setSecurityManager(admin_manager)

    def check_results(values):

        actual = tuple(
            Decimal(str(item.getResult()))
            for item in (a, b, c)
        )

        expected = tuple(
            Decimal(value)
            for value in values
        )

        require(
            actual == expected,
            "Incorrect scientific results",
        )

        print("Scientific results: {}".format(actual))

    def check_revision(previous):

        current = capture()
        ledger = current["ledger"]

        require(
            ledger["snapshot"][1]
            == previous["snapshot"][1] + 1,
            "Incorrect scientific revision",
        )

        require(
            ledger["snapshot"][2]
            == current["fingerprint"],
            "Scientific fingerprint mismatch",
        )

        require(
            ledger["revisions"][:-1]
            == previous["revisions"],
            "Previous scientific history modified",
        )

        require(
            ledger["revisions"][-1]["actor_id"]
            == user_id,
            "Incorrect scientific contributor",
        )

        require(
            current["calculations"]
            == baseline["calculations"],
            "Shared calculation modified",
        )

        require(
            current["states"] == baseline["states"],
            "Unexpected workflow change",
        )

    print("===== A: INDIRECT DEPENDENT PERMISSION =====")

    restriction = transaction.savepoint(
        optimistic=True
    )

    native_calls = []

    original_set_field = view.set_field

    def observed_set_field(obj, name, value):

        native_calls.append(api.get_uid(obj))

        return original_set_field(obj, name, value)

    try:

        c.manage_permission(
            FieldEditAnalysisResult,
            roles=["Manager"],
            acquire=0,
        )

        manager = login()

        for item in (a, b):

            require(
                manager.checkPermission(
                    EditResults, item
                ),
                "Source or direct dependent permission missing",
            )

            require(
                manager.checkPermission(
                    FieldEditAnalysisResult, item
                ),
                "Source or direct field permission missing",
            )

        require(
            not manager.checkPermission(
                FieldEditAnalysisResult, c
            ),
            "Indirect restriction not effective",
        )

        view.set_field = observed_set_field

        try:

            apply_ajax_save_queue(
                view,
                {uid_a: {"Result": "12.34"}},
            )

        except Unauthorized:

            print("[PASS] Indirect dependent permission enforced")

        else:

            raise RuntimeError(
                "Unauthorized indirect mutation accepted"
            )

        require(
            not native_calls,
            "Native mutation executed before permission denial",
        )

        print("[PASS] No native write executed")

    finally:

        view.set_field = original_set_field

        setSecurityManager(admin_manager)

        restriction.rollback()

    require(
        capture() == baseline,
        "Denied operation changed scientific evidence",
    )

    print("[PASS] Three scientific results preserved")

    print("===== B: AUTHORIZED MULTI-LEVEL RECALCULATION =====")

    updated, snapshots = save("12.34")

    check_results(("12.34", "24.68", "25.68"))

    check_revision(baseline["ledger"])

    require(
        len(snapshots) == 1,
        "Expected one scientific revision",
    )

    require(
        related_uids(updated)
        == set([uid_a, uid_b, uid_c]),
        "Incomplete native update scope",
    )

    first = capture()

    print("[PASS] Three results covered by one revision")
    print("[PASS] Real Analyst identity recorded")

    print("===== C: SECOND MULTI-LEVEL RECALCULATION =====")

    save("15.72")

    check_results(("15.72", "31.44", "32.44"))

    check_revision(first["ledger"])

    second = capture()

    print("[PASS] Scientific revision chain preserved")

    print("===== D: IDEMPOTENT MULTI-LEVEL RECALCULATION =====")

    save("15.72")

    require(
        capture() == second,
        "Identical recalculation changed scientific evidence",
    )

    print("[PASS] Identical calculation is idempotent")

    print("===== E: DIRECT CALCULATED RESULT CONTROL =====")

    for uid in (uid_b, uid_c):

        login()

        try:

            try:

                apply_ajax_save_queue(
                    view,
                    {uid: {"Result": "99.99"}},
                )

            except Unauthorized:

                print("[PASS] Direct calculated edit refused")

            else:

                raise RuntimeError(
                    "Calculated result overwritten"
                )

        finally:

            setSecurityManager(admin_manager)

        require(
            capture() == second,
            "Rejected calculation edit changed data",
        )

    print("===== F: LATE THREE-ANALYSIS FAILURE =====")

    original_notify = view.notify_edited

    notified = []

    def failing_notify(obj):

        original_notify(obj)

        notified.append(api.get_uid(obj))

        if len(notified) == 3:
            raise RuntimeError(
                "Injected multi-level notification failure"
            )

    view.notify_edited = failing_notify

    try:

        try:

            save("22.22")

        except RuntimeError as exc:

            require(
                str(exc)
                == "Injected multi-level notification failure",
                "Unexpected failure",
            )

        else:

            raise RuntimeError("Late failure not detected")

    finally:

        view.notify_edited = original_notify

    require(
        set(notified) == set([uid_a, uid_b, uid_c]),
        "Native notifications incomplete",
    )

    require(
        capture() == second,
        "Multi-level rollback incomplete",
    )

    print("[PASS] Three scientific writes rolled back")
    print("[PASS] Scientific ledger preserved")

    print("===== G: UNREPORTED INDIRECT MUTATION =====")

    original_set_field = view.set_field

    def incomplete_set_field(obj, name, value):

        updated = original_set_field(obj, name, value)

        return [
            item for item in updated
            if api.get_uid(item) != uid_c
        ]

    view.set_field = incomplete_set_field

    try:

        try:

            save("33.33")

        except ValueError as exc:

            require(
                str(exc) == "Unreported scientific mutation",
                "Unexpected mutation rejection",
            )

        else:

            raise RuntimeError(
                "Unreported indirect mutation accepted"
            )

    finally:

        view.set_field = original_set_field

    require(
        capture() == second,
        "Unreported mutation rollback incomplete",
    )

    print("[PASS] Unreported indirect mutation refused")
    print("[PASS] All scientific results restored")

    print("===== H: CIRCULAR GRAPH CONTROL =====")

    try:

        resolve_transitive_dependents(
            {
                "A": set(["C"]),
                "B": set(["A"]),
                "C": set(["B"]),
            },
            {
                "A": set(["B"]),
                "B": set(["C"]),
                "C": set(["A"]),
            },
        )

    except ValueError as exc:

        require(
            str(exc) == "Circular scientific dependency",
            "Unexpected circular graph error",
        )

    else:

        raise RuntimeError("Circular graph accepted")

    print("[PASS] Circular scientific graph refused")

    print("===== I: COMPLETE MULTI-LEVEL ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Initial multi-level state not restored",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history modified",
    )

    print("[PASS] Three initial results restored")
    print("[PASS] Initial scientific fingerprint restored")
    print("[PASS] Previous scientific history preserved")
    print("[PASS] Integrated multi-level qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Multi-level fixtures and temporary user aborted")

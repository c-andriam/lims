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

    print("===== CREATE REAL DEPENDENCY ANALYST =====")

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

    a.setAnalyst(user_id)
    b.setAnalyst(user_id)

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
            "Unexpected Analyst privileges",
        )

        return manager

    print("===== A: FORBIDDEN DEPENDENT RESULT =====")

    restriction = transaction.savepoint(
        optimistic=True
    )

    native_calls = []

    original_set_field = view.set_field

    def observed_set_field(obj, name, value):

        native_calls.append(api.get_uid(obj))

        return original_set_field(obj, name, value)

    try:

        b.manage_permission(
            FieldEditAnalysisResult,
            roles=["Manager"],
            acquire=0,
        )

        manager = login()

        require(
            manager.checkPermission(EditResults, a),
            "Source result permission missing",
        )

        require(
            manager.checkPermission(
                FieldEditAnalysisResult, a
            ),
            "Source field permission missing",
        )

        require(
            not manager.checkPermission(
                FieldEditAnalysisResult, b
            ),
            "Dependent restriction not effective",
        )

        view.set_field = observed_set_field

        try:

            apply_ajax_save_queue(
                view,
                {uid_a: {"Result": "12.34"}},
            )

        except Unauthorized:

            print("[PASS] Dependent permission enforced")

        else:
            raise RuntimeError(
                "Unauthorized dependent mutation accepted"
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
        "Denied dependent edit changed scientific data",
    )

    print("[PASS] Results and ledger preserved")

    print("===== B: AUTHORIZED ANALYST RECALCULATION =====")

    manager = login()

    try:

        for item in (a, b):

            require(
                manager.checkPermission(
                    EditResults, item
                ),
                "Analyst result permission missing",
            )

            require(
                manager.checkPermission(
                    FieldEditAnalysisResult, item
                ),
                "Analyst field permission missing",
            )

        updated, snapshots = apply_ajax_save_queue(
            view,
            {uid_a: {"Result": "12.34"}},
        )

    finally:
        setSecurityManager(admin_manager)

    require(
        Decimal(str(a.getResult())) == Decimal("12.34"),
        "Incorrect source result",
    )

    require(
        Decimal(str(b.getResult())) == Decimal("24.68"),
        "Incorrect derived result",
    )

    require(
        set(api.get_uid(item) for item in updated)
        == set([uid_a, uid_b]),
        "Incomplete scientific update",
    )

    require(
        len(snapshots) == 1,
        "Incorrect revision count",
    )

    current = capture()

    require(
        current["ledger"]["snapshot"][1]
        == initial["snapshot"][1] + 1,
        "Scientific revision missing",
    )

    require(
        current["ledger"]["snapshot"][2]
        == current["fingerprint"],
        "Scientific fingerprint mismatch",
    )

    require(
        current["ledger"]["revisions"][-1]["actor_id"]
        == user_id,
        "Incorrect scientific contributor",
    )

    require(
        current["ledger"]["revisions"][:-1]
        == initial["revisions"],
        "Previous scientific history modified",
    )

    require(
        current["calculation"] == baseline["calculation"],
        "Shared calculation changed",
    )

    print("[PASS] Real Analyst recalculation succeeded")
    print("[PASS] Both results covered by one revision")
    print("[PASS] Real scientific contributor recorded")

    print("===== C: ANALYST DIRECT CALCULATED RESULT CONTROL =====")

    login()

    try:

        try:

            apply_ajax_save_queue(
                view,
                {uid_b: {"Result": "99.99"}},
            )

        except Unauthorized:

            print("[PASS] Calculated result overwrite refused")

        else:

            raise RuntimeError(
                "Direct calculated result accepted"
            )

    finally:
        setSecurityManager(admin_manager)

    require(
        capture() == current,
        "Denied calculation edit changed scientific data",
    )

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Initial scientific evidence not restored",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Complete scientific rollback")
    print("[PASS] Dependency permissions qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary Analyst and fixtures aborted")

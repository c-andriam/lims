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


    print("===== ROOT DEPENDENCY INSTRUMENT =====")

    root_method = api.create(
        site.methods,
        "Method",
        title="D16 graph source method",
    )

    root_instrument = api.create(
        site.bika_setup.bika_instruments,
        "Instrument",
        title="D16 graph source instrument",
    )

    root_certificate = api.create(
        root_instrument,
        "InstrumentCertification",
        title="D16 graph source certification",
    )

    now = DateTime()

    root_method_uid = api.get_uid(root_method)
    root_instrument_uid = api.get_uid(root_instrument)

    root_certificate.setInstrument(root_instrument_uid)
    root_certificate.setInternal(True)
    root_certificate.setDate(now - 1)
    root_certificate.setValidFrom(now - 1)
    root_certificate.setValidTo(now + 30)
    root_certificate.reindexObject()

    root_method.setInstruments([root_instrument_uid])

    source_service.setMethods([root_method_uid])
    source_service.setInstruments([root_instrument_uid])
    source_service.setMethod(root_method_uid)
    source_service.setInstrument(root_instrument_uid)

    root_method.reindexObject()
    root_instrument.reindexObject()
    source_service.reindexObject()

    require(
        root_instrument.isValid(),
        "Invalid root instrument",
    )

    print("[PASS] Valid root instrument configured")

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


    from bika.lims.interfaces import ISubmitted
    from bika.lims.interfaces import IWorkflowActionAdapter

    from senaite.trimeta.samplefields.security.ajax import (
        apply_ajax_save_queue,
    )

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )


    require(
        a.getRawMethod() == root_method_uid,
        "Root method inheritance failed",
    )

    require(
        api.get_uid(a.getInstrument()) == root_instrument_uid,
        "Root instrument inheritance failed",
    )

    print("[PASS] Native instrument inheritance confirmed")

    print("===== PREPARE CALCULATED RESULTS =====")

    apply_ajax_save_queue(
        view,
        {uid_a: {"Result": "4"}},
    )

    graph = (a, b, c, d)

    for item, expected in zip(graph, (4, 8, 12, 20)):

        require(
            float(item.getResult()) == expected,
            "Incorrect calculated result",
        )

        require(
            not ISubmitted.providedBy(item),
            "Unexpected initial submission",
        )

    print("[PASS] Calculated graph ready")

    before = capture()

    request.form.clear()

    adapter = queryMultiAdapter(
        (sample, request),
        interface=IWorkflowActionAdapter,
        name="workflow_action_submit",
    )

    require(
        isinstance(adapter, TrimetaSubmitAdapter),
        "Unexpected scientific submission adapter",
    )


    import json
    import uuid

    from AccessControl import getSecurityManager
    from AccessControl.SecurityManagement import (
        newSecurityManager,
        setSecurityManager,
    )
    from plone.protect.authenticator import createToken
    from senaite.core.permissions import (
        EditResults,
        EditFieldResults,
    )

    admin_manager = getSecurityManager()

    def create_user(role):

        user_id = "d16_{}_{}".format(
            role.lower(),
            uuid.uuid4().hex[:10],
        )

        site.portal_membership.addMember(
            user_id,
            uuid.uuid4().hex,
            [role],
            [],
        )

        user = site.acl_users.getUserById(user_id)

        require(
            user is not None,
            "Temporary user missing",
        )

        return user.__of__(site.acl_users)

    def prepare_request(queue, method="POST", csrf=None):

        request.form.pop("_authenticator", None)
        request.other.pop("_authenticator", None)

        request.environ.pop("HTTP_X_CSRF_TOKEN", None)
        request.other.pop("HTTP_X_CSRF_TOKEN", None)

        request.environ["REQUEST_METHOD"] = method

        request.set("REQUEST_METHOD", method)

        request.environ["CONTENT_TYPE"] = "application/json"

        if csrf is not None:

            request.environ["HTTP_X_CSRF_TOKEN"] = csrf

        request.set(
            "BODY",
            json.dumps({"save_queue": queue}),
        )

        request.response.setStatus(200)

        require(
            request.get("REQUEST_METHOD") == method,
            "Incorrect HTTP method",
        )

        require(
            request.getHeader("X-CSRF-TOKEN") == csrf,
            "Incorrect CSRF header",
        )

    def resolve(context, name):

        view = queryMultiAdapter(
            (context, request),
            name=name,
        )

        require(
            view is not None,
            "Scientific browser view missing",
        )

        require(
            isinstance(view, ScientificListingMixin),
            "Scientific HTTP mixin not selected",
        )

        return view


    analyst = create_user("Analyst")

    for item in graph:
        item.setAnalyst(analyst.getId())

    before = capture()

    def submit_graph():

        newSecurityManager(request, analyst)

        try:

            roles = getSecurityManager().getUser().getRolesInContext(a)

            require("Analyst" in roles, "Analyst role missing")
            require("Manager" not in roles, "Administrative privilege")

            prepare_request({}, method="POST", csrf=createToken())

            request.set("BODY", json.dumps({
                "uids": [uid_d],
                "transition": "submit",
                "chained_uids": [uid_d],
            }))

            listing = resolve(sample, table_name)
            listing.publishTraverse(request, "do_action_for")

            return json.loads(listing())

        finally:
            setSecurityManager(admin_manager)


    print("===== EXPIRED ROOT DEPENDENCY INSTRUMENT =====")

    expiry = transaction.savepoint(optimistic=True)

    try:

        root_certificate.setValidTo(DateTime() - 0.5)
        root_certificate.reindexObject()

        require(
            not root_instrument.isValid(),
            "Instrument expiry ineffective",
        )

        print("[PASS] Root instrument expired")

        try:
            submit_graph()

        except Unauthorized as exc:

            print("Scientific refusal: {}".format(exc))

            require(
                str(exc) == "Assigned scientific instrument invalid",
                "Unexpected scientific refusal",
            )

        else:
            raise RuntimeError(
                "Graph with expired dependency instrument submitted"
            )

        require(
            capture() == before,
            "Rejected graph modified scientific evidence",
        )

        require(
            not any(
                ISubmitted.providedBy(item)
                for item in graph
            ),
            "Rejected graph modified submission markers",
        )

        print("[PASS] Expired dependency instrument refused")
        print("[PASS] Entire scientific graph preserved")

    finally:
        expiry.rollback()

    require(
        root_instrument.isValid(),
        "Root instrument restoration failed",
    )

    print("[PASS] Valid certification restored")

    print("===== AUTHORIZED ANALYST GRAPH =====")

    response = submit_graph()

    require(not response.get("errors"), "AJAX submission errors")

    require(
        set(response["uids"]) == uids(graph),
        "Incomplete AJAX response scope",
    )

    for item in graph:
        require(
            api.get_workflow_status_of(item) == "to_be_verified",
            "Incomplete graph submission",
        )
        require(ISubmitted.providedBy(item), "Missing marker")

    after = capture()

    for key in ("analyses", "ledger", "calculations"):
        require(after[key] == before[key], "Scientific evidence modified")

    require(
        after["states"][4] == before["states"][4],
        "Independent analysis modified",
    )

    print("[PASS] Authorized Analyst cascade")
    print("[PASS] Four affected AJAX UIDs returned")
    print("[PASS] Scientific evidence preserved")
    print("[PASS] Independent analysis preserved")
    print("[PASS] Dependency instrument qualification completed")


finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Branched qualification fixtures aborted")

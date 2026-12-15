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


    import uuid

    from AccessControl import Unauthorized
    from AccessControl import getSecurityManager

    from AccessControl.SecurityManagement import (
        newSecurityManager,
        setSecurityManager,
    )

    from senaite.core.permissions import (
        FieldEditAnalysisResult,
    )

    from senaite.trimeta.samplefields.security.ajax import (
        DeferredAnalysisDataManager,
    )

    print("===== CREATE REAL INTERIM ANALYST =====")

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

    require(user is not None, "Analyst missing")

    user = user.__of__(site.acl_users)

    for item in (a, b, c):
        item.setAnalyst(user_id)

    require(
        capture() == baseline,
        "Analyst assignment modified scientific evidence",
    )

    def login():

        newSecurityManager(request, user)

        manager = getSecurityManager()

        require(
            manager.getUser().getId() == user_id,
            "Incorrect authenticated identity",
        )

        roles = manager.getUser().getRolesInContext(b)

        require(
            "Analyst" in roles
            and "Manager" not in roles
            and "Site Administrator" not in roles,
            "Unexpected administrative privileges",
        )

        return manager

    def save(fields):

        login()

        try:

            return apply_ajax_save_queue(
                view,
                {uid_b: fields},
            )

        finally:

            setSecurityManager(admin_manager)

    def check_results(first, second, expected_b, expected_c):

        values = interim_values()

        require(
            values[first_key] == first,
            "Incorrect first interim measurement",
        )

        require(
            values[second_key] == second,
            "Incorrect second interim measurement",
        )

        for item, expected in (
            (b, expected_b),
            (c, expected_c),
        ):

            result = item.getResult()

            if expected is None:

                require(
                    result in (None, ""),
                    "Obsolete calculated result retained",
                )

            else:

                require(
                    Decimal(str(result))
                    == Decimal(expected),
                    "Incorrect scientific calculation",
                )

        print("Interims: {!r}".format(values))
        print("Calculated B: {!r}".format(b.getResult()))
        print("Dependent C: {!r}".format(c.getResult()))

    def check_revision(previous):

        current = capture()
        ledger = current["ledger"]

        require(
            ledger["snapshot"][1]
            == previous["ledger"]["snapshot"][1] + 1,
            "Incorrect scientific revision",
        )

        require(
            ledger["snapshot"][2]
            == current["fingerprint"],
            "Scientific fingerprint mismatch",
        )

        require(
            ledger["revisions"][:-1]
            == previous["ledger"]["revisions"],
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
            "Shared calculations modified",
        )

        require(
            current["states"] == baseline["states"],
            "Unexpected workflow modification",
        )

    print("===== A: DEPENDENT PERMISSION CONTROL =====")

    restriction = transaction.savepoint(
        optimistic=True
    )

    original_set = DeferredAnalysisDataManager.set
    native_calls = []

    def observed_set(manager, name, value):

        native_calls.append(name)

        return original_set(manager, name, value)

    try:

        c.manage_permission(
            FieldEditAnalysisResult,
            roles=["Manager"],
            acquire=0,
        )

        manager = login()

        try:

            require(
                b.getField("InterimFields").checkPermission(
                    "set", b
                ),
                "Native interim permission missing",
            )

            require(
                not manager.checkPermission(
                    FieldEditAnalysisResult, c
                ),
                "Dependent restriction ineffective",
            )

        finally:
            setSecurityManager(admin_manager)

        DeferredAnalysisDataManager.set = observed_set

        try:

            save({
                first_key: "12",
                second_key: "14",
            })

        except Unauthorized:

            print("[PASS] Forbidden dependent edit refused")

        else:

            raise RuntimeError(
                "Unauthorized interim operation accepted"
            )

        require(
            not native_calls,
            "Interim write executed before permission denial",
        )

        print("[PASS] No native measurement written")

    finally:

        DeferredAnalysisDataManager.set = original_set

        setSecurityManager(admin_manager)

        restriction.rollback()

    require(
        capture() == baseline,
        "Denied operation modified scientific data",
    )

    print("===== B: FIRST PARTIAL INTERIM MEASUREMENT =====")

    save({first_key: "12"})

    check_results("12", "", None, None)

    check_revision(baseline)

    partial = capture()

    print("[PASS] Partial measurement recorded")
    print("[PASS] Both calculated results remain empty")

    print("===== C: COMPLETE INTERIM MEASUREMENTS =====")

    updated, snapshots = save({
        second_key: "14",
    })

    check_results("12", "14", "13", "14")

    check_revision(partial)

    require(
        len(snapshots) == 1,
        "Expected one scientific revision",
    )

    require(
        set(api.get_uid(item) for item in updated)
        == set([uid_b, uid_c]),
        "Incomplete scientific update",
    )

    complete = capture()

    print("[PASS] Both calculated results correct")
    print("[PASS] Real Analyst recorded")

    print("===== D: SIMULTANEOUS INTERIM MODIFICATION =====")

    save({
        first_key: "18",
        second_key: "22",
    })

    check_results("18", "22", "20", "21")

    check_revision(complete)

    current = capture()

    print("[PASS] Both measurements saved atomically")

    print("===== E: IDENTICAL INTERIM VALUES =====")

    save({
        first_key: "18",
        second_key: "22",
    })

    require(
        capture() == current,
        "Identical measurements changed scientific evidence",
    )

    print("[PASS] Interim save is idempotent")

    print("===== F: REMOVE MANDATORY INTERIM MEASUREMENT =====")

    save({
        second_key: "",
    })

    check_results("18", "", None, None)

    check_revision(current)

    cleared = capture()

    print("[PASS] Obsolete mean cleared")
    print("[PASS] Obsolete dependent result cleared")
    print("[PASS] Original native inconsistency prevented")

    print("===== G: RESTORE MANDATORY MEASUREMENT =====")

    save({
        second_key: "14",
    })

    check_results("18", "14", "16", "17")

    check_revision(cleared)

    restored = capture()

    print("[PASS] Scientific calculation restored")

    print("===== H: INVALID INTERIM VALUES =====")

    for invalid in (
        "abc",
        "NaN",
        "Infinity",
        "0/0",
    ):

        try:

            save({
                first_key: invalid,
            })

        except ValueError:

            print("[PASS] Invalid measurement rejected: {}".format(
                invalid
            ))

        else:

            raise RuntimeError(
                "Invalid scientific measurement accepted"
            )

        require(
            capture() == restored,
            "Invalid measurement changed scientific evidence",
        )

    print("===== I: FORBIDDEN FIELD CONTROL =====")

    for invalid_fields in (
        {"UnknownInterim": "50"},
        {"InterimFields": []},
        {"Result": "999"},
    ):

        try:

            save(invalid_fields)

        except (Unauthorized, ValueError):

            print("[PASS] Forbidden field rejected")

        else:

            raise RuntimeError(
                "Forbidden field accepted"
            )

        require(
            capture() == restored,
            "Forbidden field changed scientific data",
        )

    print("===== J: LATE INTERIM NOTIFICATION FAILURE =====")

    original_notify = view.notify_edited

    notified = []

    def failing_notify(obj):

        check_results("20", "30", "25", "26")

        original_notify(obj)

        notified.append(api.get_uid(obj))

        if len(notified) == 2:

            raise RuntimeError(
                "Injected interim notification failure"
            )

    view.notify_edited = failing_notify

    try:

        try:

            save({
                first_key: "20",
                second_key: "30",
            })

        except RuntimeError as exc:

            require(
                str(exc)
                == "Injected interim notification failure",
                "Unexpected late failure",
            )

        else:

            raise RuntimeError("Late failure not detected")

    finally:

        view.notify_edited = original_notify

    require(
        set(notified) == set([uid_b, uid_c]),
        "Native notifications incomplete",
    )

    require(
        capture() == restored,
        "Scientific interim rollback incomplete",
    )

    print("[PASS] Both measurements rolled back")
    print("[PASS] Both calculated results restored")
    print("[PASS] Scientific ledger preserved")

    print("===== K: COMPLETE INTERIM ROLLBACK =====")

    checkpoint.rollback()

    require(
        capture() == baseline,
        "Original scientific baseline not restored",
    )

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Original scientific evidence restored")
    print("[PASS] Integrated interim qualification completed")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Temporary Analyst and interim fixtures aborted")

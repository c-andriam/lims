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

    from senaite.trimeta.samplefields.defaults import (
        setup_dynamic_calculation,
    )

    from senaite.trimeta.samplefields.browser import (
        repetitions as repetitions_view,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        collect_calculation,
    )

    site.setupCurrentSkin(request)

    original_ledger = read_ledger(primary)

    print("===== CREATE REPETITIONS FIXTURE =====")

    calculation = setup_dynamic_calculation(site)

    require(
        calculation is not None,
        "Dynamic calculation unavailable",
    )

    calculation_before = collect_calculation(calculation)

    record = make_record()

    record.pop("NumSamples", None)

    service = api.get_object(record["Analyses"][0])

    service.setCalculation(calculation)
    service.reindexObject()

    sample = create_analysisrequest(
        client,
        request,
        record,
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 1,
        "Unexpected scientific scope",
    )

    analysis = analyses[0]

    initial = read_ledger(sample)

    require(
        initial is not None,
        "Missing initial scientific ledger",
    )

    require(
        initial["snapshot"][2] ==
        protected_scientific_snapshot(sample)[2],
        "Initial scientific fingerprint mismatch",
    )

    require(
        repetitions_view.can_edit(analysis, request),
        "Native repetitions permissions not granted",
    )

    view = repetitions_view.RepetitionsView(
        analysis,
        request,
    )

    print("[PASS] Native repetitions fixture created")
    print("[PASS] Initial scientific evidence valid")
    print("[PASS] Native edit permissions confirmed")

    print("===== A: FIRST REPETITIONS SAVE =====")

    request.form["revision"] = repetitions_view.revision(
        analysis
    )

    view.values = ["12.00", "14.00"]

    view.save()

    after = read_ledger(sample)

    print("Result: {!r}".format(analysis.getResult()))
    print("Revision: {}".format(after["snapshot"][1]))

    require(
        Decimal(str(analysis.getResult())) == Decimal("13"),
        "Incorrect calculated mean",
    )

    require(
        after["snapshot"][1] == initial["snapshot"][1] + 1,
        "Scientific revision missing",
    )

    require(
        after["snapshot"][2] ==
        protected_scientific_snapshot(sample)[2],
        "Incorrect scientific fingerprint",
    )

    require(
        after["revisions"][-1]["actor_id"] == "d16_admin",
        "Incorrect scientific contributor",
    )

    require(
        collect_calculation(calculation) == calculation_before,
        "Shared calculation changed",
    )

    print("[PASS] Calculated mean correct")
    print("[PASS] Scientific revision recorded")
    print("[PASS] Shared calculation preserved")

    print("===== B: IDENTICAL REPETITIONS =====")

    request.form["revision"] = repetitions_view.revision(
        analysis
    )

    view.values = ["12.00", "14.00"]

    view.save()

    require(
        read_ledger(sample) == after,
        "Identical repetitions created a revision",
    )

    print("[PASS] Identical repetitions are idempotent")

    print("===== C: STALE FORM CONTROL =====")

    request.form["revision"] = "invalid-revision"

    view.values = ["30.00", "40.00"]

    try:
        view.save()

    except ValueError:
        print("[PASS] Stale form refused")

    else:
        raise RuntimeError("Stale form accepted")

    require(
        read_ledger(sample) == after,
        "Stale form changed scientific history",
    )

    require(
        Decimal(str(analysis.getResult())) == Decimal("13"),
        "Stale form changed result",
    )

    print("===== D: LATE SAVE FAILURE =====")

    request.form["revision"] = repetitions_view.revision(
        analysis
    )

    original_notify = repetitions_view.notify

    def fail_notify(event):
        raise RuntimeError("Injected late repetition failure")

    repetitions_view.notify = fail_notify

    try:

        view.values = ["20.00", "24.00"]

        try:
            view.save()

        except RuntimeError as exc:

            require(
                str(exc) == "Injected late repetition failure",
                "Unexpected failure",
            )

        else:
            raise RuntimeError("Expected failure missing")

    finally:
        repetitions_view.notify = original_notify

    require(
        Decimal(str(analysis.getResult())) == Decimal("13"),
        "Failed save changed result",
    )

    require(
        read_ledger(sample) == after,
        "Failed save changed scientific history",
    )

    require(
        protected_scientific_snapshot(sample)[2] ==
        after["snapshot"][2],
        "Scientific graph not restored",
    )

    print("[PASS] Late failure rolled back")
    print("[PASS] Result and ledger preserved")
    print("[PASS] Scientific fingerprint restored")

    require(
        read_ledger(primary) == original_ledger,
        "Existing scientific history changed",
    )

    print("[PASS] Existing scientific history preserved")
    print("[PASS] C07 native repetitions qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C07 qualification data aborted")

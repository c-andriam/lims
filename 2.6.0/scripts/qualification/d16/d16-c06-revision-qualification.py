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



    from bika.lims.utils.analysisrequest import receive_sample

    from senaite.trimeta.samplefields.security.revision import (
        apply_scientific_mutation,
        protected_scientific_snapshot,
    )

    from senaite.trimeta.samplefields.security.provenance import (
        contributors_from_ledger,
    )

    site.setupCurrentSkin(request)

    receive_sample(primary)

    analysis = resolve_sample_analyses(primary)[0]

    initial = read_ledger(primary)
    original_result = analysis.getResult()

    require(
        initial is not None,
        "Missing initial ledger",
    )

    baseline = transaction.savepoint(optimistic=True)

    print("===== A: TRACKED SCIENTIFIC MUTATION =====")

    result, revision2 = apply_scientific_mutation(
        primary,
        lambda: analysis.setResult("12.34"),
    )

    require(
        revision2[1] == initial["snapshot"][1] + 1,
        "Scientific revision was not advanced",
    )

    require(
        revision2[2] ==
        protected_scientific_snapshot(primary)[2],
        "Revision fingerprint does not match live data",
    )

    ledger2 = read_ledger(primary)

    require(
        ledger2["revisions"][-1]["actor_id"] == "d16_admin",
        "Incorrect scientific contributor",
    )

    require(
        ledger2["revisions"][:-1] == initial["revisions"],
        "Previous scientific history modified",
    )

    require(
        ledger2["revisions"][-1]["reason"] == "data_change",
        "Incorrect revision reason",
    )

    print("[PASS] Scientific result recorded")
    print("[PASS] Scientific revision advanced")
    print("[PASS] Authenticated contributor recorded")
    print("[PASS] Previous history preserved")

    print("===== B: IDENTICAL RESULT CONTROL =====")

    result, unchanged = apply_scientific_mutation(
        primary,
        lambda: analysis.setResult("12.34"),
    )

    require(
        unchanged == revision2,
        "Identical result created another revision",
    )

    require(
        read_ledger(primary) == ledger2,
        "Identical result modified scientific history",
    )

    print("[PASS] No unnecessary scientific revision")

    print("===== C: SUCCESSIVE SCIENTIFIC MUTATIONS =====")

    result, revision3 = apply_scientific_mutation(
        primary,
        lambda: analysis.setResult("15.72"),
    )

    require(
        revision3[1] == revision2[1] + 1,
        "Incorrect successive revision number",
    )

    require(
        revision3[2] != revision2[2],
        "Successive fingerprint did not change",
    )

    ledger3 = read_ledger(primary)

    require(
        ledger3["revisions"][:-1] == ledger2["revisions"],
        "Successive mutation modified previous history",
    )

    require(
        contributors_from_ledger(
            ledger3, primary_uid
        ) == ("d16_admin",),
        "Invalid contributor history",
    )

    print("[PASS] Successive revision recorded")
    print("[PASS] Scientific revision chain preserved")

    print("===== D: LATE MUTATION FAILURE =====")

    def failing_mutation():
        analysis.setResult("99.99")
        raise RuntimeError("Injected scientific failure")

    try:
        apply_scientific_mutation(
            primary,
            failing_mutation,
        )

    except RuntimeError as exc:

        require(
            str(exc) == "Injected scientific failure",
            "Unexpected mutation failure",
        )

    else:
        raise RuntimeError("Expected mutation failure missing")

    require(
        analysis.getResult() == "15.72",
        "Failed mutation was not rolled back",
    )

    require(
        read_ledger(primary) == ledger3,
        "Failed mutation changed the ledger",
    )

    print("[PASS] Failed result mutation rolled back")
    print("[PASS] Scientific revision unchanged")

    print("===== E: UNTRACKED MUTATION CONTROL =====")

    stale_checkpoint = transaction.savepoint(
        optimistic=True
    )

    analysis.setResult("88.88")

    calls = []

    def unauthorized_reconciliation():
        calls.append(True)
        analysis.setResult("77.77")

    try:
        apply_scientific_mutation(
            primary,
            unauthorized_reconciliation,
        )

    except ValueError as exc:

        require(
            str(exc) == "Untracked scientific modification",
            "Unexpected stale revision rejection",
        )

    else:
        raise RuntimeError(
            "Untracked scientific mutation was accepted"
        )

    require(
        not calls,
        "Mutation executed with stale scientific evidence",
    )

    require(
        read_ledger(primary) == ledger3,
        "Untracked mutation was attributed retrospectively",
    )

    print("[PASS] Stale scientific evidence rejected")
    print("[PASS] No retrospective contributor attribution")

    stale_checkpoint.rollback()

    print("===== F: COMPLETE TRANSACTION ROLLBACK =====")

    baseline.rollback()

    require(
        read_ledger(primary) == initial,
        "Original scientific ledger not restored",
    )

    require(
        analysis.getResult() == original_result,
        "Original scientific result not restored",
    )

    require(
        protected_scientific_snapshot(primary)[2] ==
        initial["snapshot"][2],
        "Original scientific fingerprint not restored",
    )

    print("[PASS] Original scientific result restored")
    print("[PASS] Original scientific ledger restored")
    print("[PASS] Original scientific fingerprint restored")

    print("[PASS] C06 native qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C06 qualification transaction aborted")

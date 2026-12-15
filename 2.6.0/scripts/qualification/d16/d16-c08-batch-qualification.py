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
        apply_scientific_mutations,
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)

    samples = [
        sample for sample in client.objectValues()
        if sample.portal_type == "AnalysisRequest"
    ]

    samples.sort(key=lambda item: item.getId())

    require(len(samples) == 2, "Unexpected sample count")

    for sample in samples:
        receive_sample(sample)

    first, second = samples

    a = resolve_sample_analyses(first)[0]
    b = resolve_sample_analyses(second)[0]

    initial = tuple(
        read_ledger(sample)
        for sample in samples
    )

    original_results = (
        a.getResult(),
        b.getResult(),
    )

    baseline = transaction.savepoint(optimistic=True)

    def check_current(records):

        for sample, record in zip(samples, records):

            require(
                read_ledger(sample) == record,
                "Scientific ledger mismatch",
            )

            require(
                protected_scientific_snapshot(sample)[2]
                == record["snapshot"][2],
                "Live scientific fingerprint mismatch",
            )

    check_current(initial)

    print("===== A: TWO-SAMPLE SCIENTIFIC MUTATION =====")

    def mutate_both():
        a.setResult("12.34")
        b.setResult("56.78")
        return "complete"

    result, snapshots = apply_scientific_mutations(
        samples,
        mutate_both,
    )

    require(result == "complete", "Mutation result lost")

    require(
        tuple(item[1] for item in snapshots) == (2, 2),
        "Both scientific revisions must advance",
    )

    current = tuple(
        read_ledger(sample)
        for sample in samples
    )

    check_current(current)

    for previous, record in zip(initial, current):

        require(
            record["revisions"][:-1] ==
            previous["revisions"],
            "Previous scientific history modified",
        )

        require(
            record["revisions"][-1]["actor_id"] ==
            "d16_admin",
            "Incorrect contributor",
        )

    print("[PASS] Both sample revisions advanced")
    print("[PASS] Both fingerprints are current")
    print("[PASS] Both histories preserved")

    print("===== B: ONLY ONE SAMPLE CHANGES =====")

    result, snapshots = apply_scientific_mutations(
        samples,
        lambda: a.setResult("15.72"),
    )

    require(
        tuple(item[1] for item in snapshots) == (3, 2),
        "Unchanged sample advanced unexpectedly",
    )

    current = tuple(
        read_ledger(sample)
        for sample in samples
    )

    check_current(current)

    print("[PASS] Only changed sample advanced")

    print("===== C: LATE BATCH FAILURE =====")

    def failing_mutation():
        a.setResult("99.99")
        b.setResult("88.88")
        raise RuntimeError("Injected batch failure")

    try:

        apply_scientific_mutations(
            samples,
            failing_mutation,
        )

    except RuntimeError as exc:

        require(
            str(exc) == "Injected batch failure",
            "Unexpected batch exception",
        )

    else:
        raise RuntimeError("Expected batch failure missing")

    require(
        a.getResult() == "15.72",
        "First sample not restored",
    )

    require(
        b.getResult() == "56.78",
        "Second sample not restored",
    )

    check_current(current)

    print("[PASS] Both sample results restored")
    print("[PASS] Both ledgers preserved")

    print("===== D: STALE SECOND SAMPLE =====")

    checkpoint = transaction.savepoint(optimistic=True)

    b.setResult("77.77")

    calls = []

    def forbidden_mutation():
        calls.append(True)
        a.setResult("44.44")

    try:

        apply_scientific_mutations(
            samples,
            forbidden_mutation,
        )

    except ValueError as exc:

        require(
            str(exc) == "Untracked scientific modification",
            "Unexpected stale-sample error",
        )

    else:
        raise RuntimeError("Stale second sample accepted")

    require(not calls, "Mutation unexpectedly executed")

    require(
        a.getResult() == "15.72",
        "First sample modified",
    )

    checkpoint.rollback()

    check_current(current)

    print("[PASS] Entire batch rejected before mutation")

    print("===== E: DUPLICATE SAMPLE CONTROL =====")

    try:

        apply_scientific_mutations(
            (first, first),
            forbidden_mutation,
        )

    except ValueError as exc:

        require(
            str(exc) == "Duplicate scientific sample",
            "Unexpected duplicate error",
        )

    else:
        raise RuntimeError("Duplicate sample accepted")

    require(not calls, "Duplicate mutation executed")

    check_current(current)

    print("[PASS] Duplicate scientific sample rejected")

    print("===== F: COMPLETE ROLLBACK =====")

    baseline.rollback()

    check_current(initial)

    require(
        (a.getResult(), b.getResult()) == original_results,
        "Original results not restored",
    )

    print("[PASS] Both original results restored")
    print("[PASS] Both original ledgers restored")
    print("[PASS] C08 multi-sample qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C08 qualification data aborted")

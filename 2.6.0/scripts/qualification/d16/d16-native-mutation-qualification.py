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


    import zope.event

    from Acquisition import aq_base
    from bika.lims.utils.analysisrequest import receive_sample

    from senaite.trimeta.samplefields.security.snapshot import (
        analysis_graph_fingerprint,
    )

    site.setupCurrentSkin(request)

    receive_sample(primary)

    analyses = resolve_sample_analyses(primary)
    analysis = analyses[0]

    ledger_before = read_ledger(primary)

    require(
        ledger_before is not None,
        "Missing scientific ledger",
    )

    fingerprint_before = analysis_graph_fingerprint(analyses)

    result_before = analysis.getResult()

    result_after = "12.34"

    if result_before == result_after:
        result_after = "15.72"

    events = []

    def observe(event):

        context = getattr(event, "object", None)

        if context is None:
            return

        if aq_base(context) is aq_base(analysis):
            target = "analysis"

        elif aq_base(context) is aq_base(primary):
            target = "sample"

        else:
            return

        events.append((
            target,
            type(event).__module__,
            type(event).__name__,
        ))

    print("===== SCIENTIFIC MUTATION BASELINE =====")

    print("Sample: {}".format(primary.getId()))

    print("Analysis: {}".format(analysis.getId()))

    print("Original result: {!r}".format(result_before))

    print("Ledger revision: {}".format(
        ledger_before["snapshot"][1]
    ))

    print("Live fingerprint: {}".format(
        fingerprint_before
    ))

    print("Stored fingerprint: {}".format(
        ledger_before["snapshot"][2]
    ))

    checkpoint = transaction.savepoint(optimistic=True)

    zope.event.subscribers.append(observe)

    try:

        print("===== DIRECT NATIVE RESULT MUTATION =====")

        analysis.setResult(result_after)

        print("New result: {!r}".format(
            analysis.getResult()
        ))

        require(
            analysis.getResult() != result_before,
            "Native result mutation failed",
        )

        fingerprint_after = analysis_graph_fingerprint(
            resolve_sample_analyses(primary)
        )

        require(
            fingerprint_after != fingerprint_before,
            "Scientific mutation not detected",
        )

        print("[PASS] Scientific fingerprint changed")

        print("===== EVENTS DURING DIRECT MUTATION =====")

        print("Event count: {}".format(len(events)))

        for item in events:
            print(item)

        print("===== CURRENT LEDGER BEHAVIOR =====")

        ledger_after = read_ledger(primary)

        print("Ledger revision after mutation: {}".format(
            ledger_after["snapshot"][1]
        ))

        print("Ledger matches live fingerprint: {}".format(
            ledger_after["snapshot"][2] == fingerprint_after
        ))

        print("Ledger unchanged: {}".format(
            ledger_after == ledger_before
        ))

        events[:] = []

        print("===== EXPLICIT NATIVE REINDEX =====")

        analysis.reindexObject()

        print("Event count: {}".format(len(events)))

        for item in events:
            print(item)

    finally:
        zope.event.subscribers.remove(observe)
        checkpoint.rollback()

    print("===== ROLLBACK CONTROL =====")

    restored = resolve_sample_analyses(primary)

    require(
        analysis_graph_fingerprint(restored) ==
        fingerprint_before,
        "Original scientific fingerprint not restored",
    )

    require(
        read_ledger(primary) == ledger_before,
        "Original scientific ledger not restored",
    )

    require(
        restored[0].getResult() == result_before,
        "Original result not restored",
    )

    print("[PASS] Original result restored")
    print("[PASS] Original fingerprint restored")
    print("[PASS] Original ledger preserved")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Mutation qualification transaction aborted")

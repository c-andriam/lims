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


    import binascii

    from Acquisition import aq_base
    from AccessControl import getSecurityManager
    from Products.Archetypes.interfaces import IObjectInitializedEvent
    from bika.lims.interfaces import IAnalysisRequest
    from zope.component import getGlobalSiteManager
    from ZODB.utils import z64

    from senaite.trimeta.samplefields.security.lifecycle import (
        authenticated_actor,
    )
    from senaite.trimeta.samplefields.security.snapshot import (
        analysis_graph_fingerprint,
    )

    def inspect_sample(sample):
        obj = aq_base(sample)

        return {
            "uid": api.get_uid(sample),
            "serial": binascii.hexlify(obj._p_serial),
            "new_object": obj._p_serial == z64,
            "temporary": api.is_temporary(sample),
            "parent": bool(sample.getParentAnalysisRequest()),
            "primary": bool(sample.getPrimaryAnalysisRequest()),
            "descendants": len(
                sample.getDescendants(all_descendants=True)
            ),
            "actor": authenticated_actor(
                getSecurityManager(), sample
            ),
            "contained_analyses": len([
                item for item in sample.objectValues()
                if item.portal_type == "Analysis"
            ]),
        }

    print("===== EXISTING PERSISTENT SAMPLE =====")

    existing = inspect_sample(primary)

    print(json.dumps(existing, indent=2))

    require(
        not existing["new_object"],
        "Existing sample appears new",
    )

    observations = []

    def observe_initialization(sample, event):
        facts = inspect_sample(sample)

        try:
            analyses = resolve_sample_analyses(sample)

            facts["scope_count"] = len(analyses)

            facts["fingerprint"] = (
                analysis_graph_fingerprint(analyses)
            )

        except Exception as exc:
            facts["scope_error"] = repr(exc)

        observations.append(facts)

        print("===== NATIVE INITIALIZATION EVENT =====")
        print(json.dumps(facts, indent=2))

    gsm = getGlobalSiteManager()

    interfaces = (
        IAnalysisRequest,
        IObjectInitializedEvent,
    )

    gsm.registerHandler(
        observe_initialization,
        interfaces,
    )

    try:
        cases = (
            ("ORDINARY", None),
            ("SECONDARY", "PrimaryAnalysisRequest"),
            ("PARTITION", "ParentAnalysisRequest"),
        )

        for label, field in cases:

            print("===== {} CREATION =====".format(label))

            checkpoint = transaction.savepoint(
                optimistic=True
            )

            observations[:] = []

            try:
                samples = native_class.create_samples(
                    view,
                    [make_record(field)],
                )

                require(
                    len(samples) == 1,
                    "Incorrect sample count",
                )

                sample = samples[0]

                after = inspect_sample(sample)

                print("===== AFTER NATIVE FACTORY =====")
                print(json.dumps(after, indent=2))

                events = [
                    item for item in observations
                    if item["uid"] == after["uid"]
                ]

                require(
                    len(events) == 1,
                    "Unexpected initialization event count",
                )

                facts = events[0]

                require(
                    facts["new_object"],
                    "Creation event object is not new",
                )

                require(
                    not facts["temporary"],
                    "Creation event object still temporary",
                )

                require(
                    facts["actor"] == "d16_admin",
                    "Unexpected creation actor",
                )

                require(
                    facts["contained_analyses"] == 1,
                    "Analyses missing at initialization event",
                )

                if label == "ORDINARY":

                    require(
                        facts.get("scope_count") == 1,
                        "Ordinary scope unavailable at event",
                    )

                    fingerprint = analysis_graph_fingerprint(
                        resolve_sample_analyses(sample)
                    )

                    require(
                        facts.get("fingerprint") == fingerprint,
                        "Fingerprint changed after event",
                    )

                    print("[PASS] Scientific scope ready at event")

                print("[PASS] Native event observed: " + label)

            finally:
                checkpoint.rollback()

            require(
                baseline() == initial,
                "Diagnostic rollback failed",
            )

    finally:
        gsm.unregisterHandler(
            observe_initialization,
            interfaces,
        )

    print("[PASS] Existing sample distinguished from new objects")
    print("[PASS] Native event diagnostic completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Diagnostic transaction aborted")

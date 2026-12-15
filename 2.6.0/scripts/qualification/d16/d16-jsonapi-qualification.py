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


    import inspect

    from senaite.jsonapi import api as jsonapi

    from senaite.trimeta.samplefields.security.snapshot import (
        analysis_graph_fingerprint,
    )

    site.setupCurrentSkin(request)

    print("===== JSON API PROFILE STATUS =====")

    print(site.portal_setup.getLastVersionForProfile(
        "senaite.jsonapi:default"
    ))

    print("===== JSON API NATIVE FACTORY =====")

    print(inspect.getargspec(
        jsonapi.create_analysisrequest
    ))

    before = read_ledger(primary)

    record = make_record()

    record.pop("NumSamples", None)

    print("===== ORDINARY SAMPLE THROUGH JSON API =====")

    sample = jsonapi.create_analysisrequest(
        client,
        **record
    )

    require(
        sample is not None,
        "JSON API did not return a sample",
    )

    require(
        sample.portal_type == "AnalysisRequest",
        "Unexpected JSON API object type",
    )

    uid = api.get_uid(sample)

    require(
        uid != primary_uid,
        "JSON API reused existing sample UID",
    )

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 1,
        "Incorrect JSON API scientific scope",
    )

    ledger = read_ledger(sample)

    print("Sample: {}".format(sample.getId()))
    print("UID: {}".format(uid))

    print("State: {}".format(
        api.get_workflow_status_of(sample)
    ))

    print("Scientific ledger present: {}".format(
        ledger is not None
    ))

    if ledger is not None:

        expected = (
            uid,
            1,
            analysis_graph_fingerprint(analyses),
        )

        require(
            ledger["snapshot"] == expected,
            "Incorrect JSON API initial snapshot",
        )

        require(
            len(ledger["revisions"]) == 1,
            "Unexpected initial revision history",
        )

        require(
            ledger["revisions"][0]["actor_id"] == "d16_admin",
            "Incorrect JSON API scientific actor",
        )

        require(
            ledger["approvals"] == (),
            "Unexpected automatic approval",
        )

        require(
            ledger.get("technical_verifications", ()) == (),
            "Unexpected automatic verification",
        )

        print("[PASS] Initial snapshot matches live data")
        print("[PASS] Correct scientific creator")
        print("[PASS] No automatic scientific authorization")

    else:

        print("[REVIEW] JSON API sample has no ledger")

    require(
        read_ledger(primary) == before,
        "Existing scientific history modified",
    )

    print("[PASS] Existing history preserved")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] JSON API qualification transaction aborted")

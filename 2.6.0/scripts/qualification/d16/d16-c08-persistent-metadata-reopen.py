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



    from AccessControl import Unauthorized
    from Acquisition import aq_base

    from bika.lims.interfaces import (
        IWorksheetFolder,
        IWorkflowActionAdapter,
        ISubmitted,
    )

    from bika.lims.utils.analysisrequest import receive_sample

    from zope.component import queryMultiAdapter

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)


    import json

    from AccessControl import Unauthorized

    from senaite.trimeta.samplefields.security.ledger import (
        read_ledger,
        get_metadata_locks,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
        apply_scientific_mutation,
    )

    with open("/tmp/d16-lock-commit-evidence.json") as stream:
        evidence = json.load(stream)

    uid = evidence["analysis_uid"]
    analysis = api.get_object_by_uid(uid, None)

    require(analysis is not None, "Committed analysis missing")

    sample = analysis.getRequest()
    record = read_ledger(sample)

    require(
        analysis.getResult() in (None, ""),
        "Cleared result not persisted",
    )

    require(
        uid in get_metadata_locks(record),
        "Persistent metadata lock missing",
    )

    require(
        record["snapshot"] == tuple(evidence["snapshot"]),
        "Committed snapshot mismatch",
    )

    require(
        protected_scientific_snapshot(sample)[2]
        == record["snapshot"][2],
        "Scientific fingerprint mismatch",
    )

    print("[PASS] Independent Zope process recovered committed lock")

    try:
        apply_scientific_mutation(
            sample,
            lambda: analysis.setUnit(evidence["next_unit"]),
        )
    except Unauthorized as exc:
        require(
            "Scientific metadata locked by existing result" in str(exc),
            "Unexpected rejection",
        )
    else:
        raise RuntimeError("Persistent lock bypassed after reopening")

    require(read_ledger(sample) == record, "Scientific ledger changed")

    print("[PASS] Metadata mutation refused after reopening")
    print("[PASS] Persistent metadata qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

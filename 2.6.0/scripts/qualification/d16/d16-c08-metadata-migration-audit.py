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

    from senaite.trimeta.samplefields.security.ledger import (
        read_ledger,
        get_metadata_locks,
    )

    from senaite.trimeta.samplefields.security.metadata import (
        capture_metadata_state,
    )

    from senaite.trimeta.samplefields.security.revision import (
        capture_revision,
    )

    counts = {
        "samples": 0,
        "missing_ledger": 0,
        "valid_legacy_ledger": 0,
        "invalid_or_unsupported": 0,
        "analyses": 0,
        "existing_locks": 0,
        "results_without_lock": 0,
        "empty_without_lock": 0,
    }

    print("===== SCIENTIFIC MIGRATION DRY RUN =====")

    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest"
    )

    for brain in brains:

        sample = brain.getObject()

        counts["samples"] += 1

        try:
            record = read_ledger(sample)

            if record is None:
                counts["missing_ledger"] += 1
                continue

            capture_revision(sample)

            analyses = resolve_sample_analyses(sample)

            states = capture_metadata_state(analyses)
            locks = get_metadata_locks(record)

            require(
                locks.issubset(states),
                "Unknown locked analysis UID",
            )

        except (ValueError, RuntimeError) as exc:

            counts["invalid_or_unsupported"] += 1

            print("[REVIEW] {}: {}".format(sample.getId(), exc))

            continue

        counts["valid_legacy_ledger"] += 1

        for uid, state in states.items():

            counts["analyses"] += 1

            if uid in locks:
                counts["existing_locks"] += 1

            elif state[0]:
                counts["results_without_lock"] += 1

            else:
                counts["empty_without_lock"] += 1

    print("===== MIGRATION INVENTORY =====")

    for key in sorted(counts):
        print("{}: {}".format(key, counts[key]))

    transaction.abort()

    print("[PASS] Read-only migration inventory completed")
    print("[PASS] No migration committed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

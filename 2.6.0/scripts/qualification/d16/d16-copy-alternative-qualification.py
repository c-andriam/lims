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


    import os
    import traceback

    from Acquisition import aq_base

    site.setupCurrentSkin(request)

    before = read_ledger(primary)

    require(
        before is not None,
        "Missing source ledger",
    )

    mode = os.environ["D16_COPY_MODE"]

    print("===== COPY MODE: {} =====".format(mode))

    try:

        if mode == "zope":

            clipboard = client.manage_copyObjects(
                ids=[primary.getId()]
            )

            pasted = client.manage_pasteObjects(
                cb_copy_data=clipboard
            )

            require(
                len(pasted) == 1,
                "Unexpected copy count",
            )

            copied = client._getOb(
                pasted[0]["new_id"]
            )

        elif mode == "api":

            skip = []

            for name, field in api.get_fields(primary).items():

                accessor = getattr(
                    field, "getMutator", None
                )

                if not callable(accessor):
                    continue

                if not callable(accessor(primary)):
                    skip.append(name)

            print("Fields without mutator: {}".format(
                sorted(skip)
            ))

            copied = api.copy_object(
                primary,
                container=client,
                skip=skip,
            )

        else:
            raise RuntimeError("Unknown copy mode")

    except Exception as exc:

        print("[BLOCKED] Native copy failed")

        print("Exception: {!r}".format(exc))

        print("Transaction doomed: {}".format(
            transaction.get().isDoomed()
        ))

        traceback.print_exc()

    else:

        copied_uid = api.get_uid(copied)

        print("Source UID: {}".format(primary_uid))
        print("Copied UID: {}".format(copied_uid))

        print("Distinct object: {}".format(
            aq_base(copied) is not aq_base(primary)
        ))

        print("Distinct UID: {}".format(
            copied_uid != primary_uid
        ))

        print("Copied state: {}".format(
            api.get_workflow_status_of(copied)
        ))

        print("Copied analyses: {}".format(len([
            item for item in copied.objectValues()
            if item.portal_type == "Analysis"
        ])))

        record = read_ledger(copied)

        print("Copied ledger present: {}".format(
            record is not None
        ))

        if record is not None:

            print("Ledger snapshot: {}".format(
                record["snapshot"]
            ))

            print("Ledger bound to copy: {}".format(
                record["snapshot"][0] == copied_uid
            ))

            print("[REVIEW] Scientific ledger on copied object")

        else:
            print("[PASS] No scientific ledger on copy")

    require(
        read_ledger(primary) == before,
        "Original scientific history changed",
    )

    print("[PASS] Original scientific history preserved")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Copy transaction aborted")

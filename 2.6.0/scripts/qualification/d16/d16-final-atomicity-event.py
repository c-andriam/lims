import os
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
from senaite.trimeta.samplefields.browser import sample_add
from senaite.trimeta.samplefields.security import creation
from transaction.interfaces import DoomedTransaction
from senaite.trimeta.samplefields.browser.sample_submit import (
    TrimetaSampleSubmitView,
)
from senaite.trimeta.samplefields.security.ledger import read_ledger
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    analysis_graph_fingerprint,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)

EVIDENCE = "/tmp/d16-native-evidence.json"
ROLLBACK_EVIDENCE = "/tmp/d16-event-rollback-evidence.json"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class InjectedLedgerFailure(Exception):
    pass


def catalog_uids(catalog, portal_type):
    return sorted(
        brain.UID
        for brain in catalog.unrestrictedSearchResults(
            portal_type=portal_type
        )
    )


def verify_existing(site, evidence):
    samples = []

    for expected in evidence:
        uid = expected["sample_uid"]

        brains = list(
            site.senaite_catalog_sample(UID=uid)
        )

        require(len(brains) == 1, "Existing sample missing")

        sample = api.get_object(brains[0])
        ledger = read_ledger(sample)
        analyses = resolve_sample_analyses(sample)

        require(len(analyses) == 1, "Invalid analysis scope")

        require(
            object_uid(analyses[0]) ==
            expected["analysis_uid"],
            "Existing analysis changed",
        )

        require(
            ledger is not None,
            "Existing ledger missing",
        )

        require(
            ledger["snapshot"] ==
            (uid, 1, expected["fingerprint"]),
            "Existing snapshot changed",
        )

        require(
            analysis_graph_fingerprint(analyses) ==
            expected["fingerprint"],
            "Existing fingerprint changed",
        )

        require(
            len(ledger["revisions"]) == 1,
            "Existing revision history changed",
        )

        require(
            ledger["revisions"][0]["actor_id"] ==
            "d16_admin",
            "Existing contributor changed",
        )

        require(
            ledger["approvals"] == (),
            "Unexpected approval",
        )

        samples.append(sample)

        print("[PASS] Existing sample: {}".format(
            sample.getId()
        ))

    return samples


def verify_absent(site, entries):
    for entry in entries:
        uid = entry["sample_uid"]

        require(
            not list(site.uid_catalog(UID=uid)),
            "Residual sample UID",
        )

        require(
            not list(site.senaite_catalog_sample(UID=uid)),
            "Residual sample catalog entry",
        )

        for analysis_uid in entry["analysis_uids"]:
            require(
                not list(site.uid_catalog(UID=analysis_uid)),
                "Residual analysis UID",
            )

            require(
                not list(site.senaite_catalog_analysis(
                    UID=analysis_uid
                )),
                "Residual analysis catalog entry",
            )

        print("[PASS] Rolled-back sample absent: " + uid)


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

    with open(EVIDENCE) as stream:
        evidence = json.load(stream)

    samples = verify_existing(site, evidence)

    client = samples[0].getClient()

    baseline = {
        "samples": catalog_uids(
            site.senaite_catalog_sample,
            "AnalysisRequest",
        ),
        "analyses": catalog_uids(
            site.senaite_catalog_analysis,
            "Analysis",
        ),
        "children": sorted(client.objectIds()),
    }

    print("===== VALIDATE CATALOG BASELINE =====")

    print("Samples: {}".format(len(baseline["samples"])))
    print("Analyses: {}".format(len(baseline["analyses"])))

    for expected in evidence:
        require(
            expected["sample_uid"] in baseline["samples"],
            "Invalid sample catalog baseline",
        )

        require(
            expected["analysis_uid"] in baseline["analyses"],
            "Invalid analysis catalog baseline",
        )

    print("[PASS] Catalog baseline includes existing objects")

    mode = os.environ.get("D16_ROLLBACK_MODE", "test")

    if mode == "verify":
        print("===== INDEPENDENT POST-COMMIT CHECK =====")

        with open(ROLLBACK_EVIDENCE) as stream:
            proof = json.load(stream)

        require(
            baseline == proof["baseline"],
            "Persistent baseline changed",
        )

        verify_absent(site, proof["rolled_back"])

        print("[PASS] No persistent residual scientific objects")

        transaction.abort()

    elif mode == "test":
        baseline_ledgers = {
            object_uid(sample): read_ledger(sample)
            for sample in samples
        }

        analysis = resolve_sample_analyses(samples[0])[0]

        record = {
            "Client": api.get_uid(client),
            "SampleType": api.get_uid(
                samples[0].getSampleType()
            ),
            "SamplingDate": DateTime(),
            "Analyses": [analysis.getServiceUID()],
            "NumSamples": 2,
        }

        view = queryMultiAdapter(
            (site, request),
            name="ajax_ar_add",
        )

        require(
            isinstance(view, TrimetaSampleSubmitView),
            "Incorrect Trimeta view",
        )

        original = creation.initialize_created_sample
        initialized = []

        def initialize_then_fail(sample, manager):
            snapshot = original(sample, manager)

            ledger = read_ledger(sample)

            require(
                ledger is not None,
                "Actual scientific initialization failed",
            )

            require(
                ledger["snapshot"] == snapshot,
                "Incorrect initialized snapshot",
            )

            uid = object_uid(sample)

            analysis_uids = [
                object_uid(item)
                for item in resolve_sample_analyses(sample)
            ]

            require(
                len(site.senaite_catalog_sample(UID=uid)) == 1,
                "Created sample not indexed",
            )

            for analysis_uid in analysis_uids:
                require(
                    len(site.senaite_catalog_analysis(
                        UID=analysis_uid
                    )) == 1,
                    "Created analysis not indexed",
                )

            initialized.append({
                "sample_uid": uid,
                "analysis_uids": analysis_uids,
            })

            print("[PASS] Actual ledger initialized: " + uid)

            if len(initialized) == 2:
                raise InjectedLedgerFailure(
                    "Failure after second scientific ledger"
                )

            return snapshot

        print("===== INJECT LATE SCIENTIFIC FAILURE =====")

        creation.initialize_created_sample = initialize_then_fail

        try:
            try:
                route = os.environ.get(
                    "D16_EVENT_ROUTE", "direct"
                )

                if route == "direct":
                    native = sample_add.SampleAddView.__mro__[1]
                    native.create_samples(view, [record])

                elif route == "trimeta":
                    view.create_samples([record])

                else:
                    raise RuntimeError("Unknown creation route")

            except InjectedLedgerFailure as exc:
                print("[PASS] Expected failure: {}".format(exc))

            else:
                raise RuntimeError("Expected failure not raised")

        finally:
            creation.initialize_created_sample = original

        require(
            len(initialized) == 2,
            "Both real initializations were not executed",
        )


        print("===== VERIFY DOOMED TRANSACTION =====")

        require(
            transaction.get().isDoomed(),
            "Failed initialization did not doom transaction",
        )

        print("[PASS] Transaction is doomed")

        try:
            transaction.commit()

        except DoomedTransaction:
            print("[PASS] Commit refused by transaction manager")

        else:
            raise RuntimeError(
                "Failed scientific transaction was committed"
            )

        transaction.abort()

        with open(ROLLBACK_EVIDENCE, "w") as stream:
            json.dump({
                "baseline": baseline,
                "rolled_back": initialized,
            }, stream, indent=2)

        print("[PASS] Failed scientific transaction aborted")

    else:
        raise RuntimeError("Unknown qualification mode")

except Exception:
    transaction.abort()
    raise

finally:
    setRequest(None)
    setSite(None)


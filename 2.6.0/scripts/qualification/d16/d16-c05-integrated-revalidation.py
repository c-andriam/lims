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

    print("===== DIRECT NATIVE CREATION CONTROL =====")

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        samples = native_class.create_samples(
            view,
            [make_record()],
        )

        require(len(samples) == 1, "Native creation failed")


        from zope.event import notify
        from Products.Archetypes.event import ObjectInitializedEvent

        sample = samples[0]
        original = read_ledger(sample)

        require(
            original is not None,
            "Native creation did not initialize ledger",
        )

        require(
            original["snapshot"][1] == 1,
            "Incorrect initial revision",
        )

        print("[PASS] Direct native creation initialized")

        notify(ObjectInitializedEvent(sample))

        require(
            read_ledger(sample) == original,
            "Duplicate initialization modified ledger",
        )

        print("[PASS] Repeated event preserved ledger")

        print("Native sample: {}".format(samples[0].getId()))

        print("Scientific ledger present: {}".format(
            read_ledger(samples[0]) is not None
        ))

    finally:
        checkpoint.rollback()

    require(baseline() == initial, "Native control rollback failed")

    cases = (
        (
            "SECONDARY",
            "PrimaryAnalysisRequest",
            "getPrimaryAnalysisRequest",
        ),
        (
            "PARTITION",
            "ParentAnalysisRequest",
            "getParentAnalysisRequest",
        ),
    )

    for label, field, accessor in cases:

        print("===== {} NATIVE CONTROL =====".format(label))

        checkpoint = transaction.savepoint(optimistic=True)

        try:
            samples = native_class.create_samples(
                view,
                [make_record(field)],
            )

            require(len(samples) == 1, "Native creation failed")

            sample = samples[0]

            verify_relation(sample, accessor)

            print("[PASS] Native creation: " + label)

            print("Sample: {}".format(sample.getId()))

            print("State: {}".format(
                api.get_workflow_status_of(sample)
            ))

            print("Scientific ledger present: {}".format(
                read_ledger(sample) is not None
            ))

        finally:
            checkpoint.rollback()

        require(
            baseline() == initial,
            "Native control rollback failed",
        )

        print("===== {} TRIMETA CREATION =====".format(label))

        checkpoint = transaction.savepoint(optimistic=True)

        try:
            try:
                samples = view.create_samples([
                    make_record(field)
                ])

            except ValueError as exc:

                print("[BLOCKED] {}: {}".format(
                    label, exc
                ))

                require(
                    baseline() == initial,
                    "Residual objects after Trimeta failure",
                )

                raise RuntimeError(
                    "Native creation regression remains: " + label
                )

            else:
                require(
                    len(samples) == 1,
                    "Incorrect Trimeta sample count",
                )

                verify_relation(samples[0], accessor)

                require(
                    read_ledger(samples[0]) is None,
                    "Unsupported sample received a scientific ledger",
                )

                print("[PASS] Native creation preserved: " + label)
                print("[PASS] No unsupported scientific ledger")

                print("Scientific ledger present: {}".format(
                    read_ledger(samples[0]) is not None
                ))

        finally:
            checkpoint.rollback()

        require(
            baseline() == initial,
            "Diagnostic rollback failed",
        )


    print("===== MIXED SCIENTIFIC BATCH =====")

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        samples = view.create_samples([
            make_record(),
            make_record("PrimaryAnalysisRequest"),
        ])

        require(len(samples) == 2, "Mixed batch incomplete")

        require(
            read_ledger(samples[0]) is not None,
            "Ordinary sample ledger missing",
        )

        verify_relation(
            samples[1],
            "getPrimaryAnalysisRequest",
        )

        require(
            read_ledger(samples[1]) is None,
            "Unsupported secondary received ledger",
        )

        print("[PASS] Ordinary sample initialized")
        print("[PASS] Secondary creation preserved")
        print("[PASS] Mixed batch handled correctly")

    finally:
        checkpoint.rollback()

    require(
        baseline() == initial,
        "Mixed batch rollback failed",
    )


    print("===== HISTORICAL PROVENANCE CONTROL =====")

    from senaite.trimeta.samplefields.security.ledger import ATTRIBUTE
    from senaite.trimeta.samplefields.security.creation import (
        on_sample_initialized,
    )

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        delattr(primary, ATTRIBUTE)

        require(
            read_ledger(primary) is None,
            "Historical control invalid",
        )

        on_sample_initialized(
            primary,
            ObjectInitializedEvent(primary),
        )

        require(
            read_ledger(primary) is None,
            "Historical provenance was reconstructed",
        )

        print("[PASS] No retrospective initialization")

    finally:
        checkpoint.rollback()

    print("===== REAL CATALOG INCONSISTENCY CONTROL =====")

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        analysis = resolve_sample_analyses(primary)[0]

        analysis_path = "/".join(
            analysis.getPhysicalPath()
        )

        analysis_uid = api.get_uid(analysis)

        catalog = site.senaite_catalog_analysis

        require(
            len(catalog.unrestrictedSearchResults(
                UID=analysis_uid
            )) == 1,
            "Invalid negative test baseline",
        )

        catalog.uncatalog_object(analysis_path)

        require(
            not list(catalog.unrestrictedSearchResults(
                UID=analysis_uid
            )),
            "Catalog entry was not removed",
        )

        require(
            analysis.getId() in primary.objectIds(),
            "Physical analysis unexpectedly removed",
        )

        try:
            resolve_sample_analyses(primary)

        except ValueError as exc:

            require(
                str(exc) == "Incomplete scientific scope",
                "Unexpected rejection reason",
            )

            print("[PASS] Missing catalog entry rejected")

        else:
            raise RuntimeError(
                "Inconsistent scientific scope accepted"
            )

    finally:
        checkpoint.rollback()

    require(
        baseline() == initial,
        "Catalog negative test rollback failed",
    )

    require(
        len(resolve_sample_analyses(primary)) == 1,
        "Restored scientific scope invalid",
    )

    print("[PASS] Catalog restored after negative test")

    print("===== FINAL BASELINE =====")

    require(baseline() == initial, "Baseline changed")

    print("[PASS] Original samples and analyses preserved")
    print("[PASS] Special creation diagnostic completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] Diagnostic transaction aborted")


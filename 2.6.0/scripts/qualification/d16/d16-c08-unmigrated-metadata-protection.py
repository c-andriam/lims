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


    from senaite.trimeta.samplefields.security.metadata_migration import (
        migrate_metadata_locks,
    )

    brains = site.senaite_catalog_sample.unrestrictedSearchResults(
        portal_type="AnalysisRequest"
    )

    samples = [brain.getObject() for brain in brains]

    require(len(samples) == 2, "Unexpected qualification inventory")

    original = [
        (sample, read_ledger(sample))
        for sample in samples
    ]

    checkpoint = transaction.savepoint(optimistic=True)


    from AccessControl import Unauthorized

    from senaite.trimeta.samplefields.security.metadata import (
        check_existing_result_metadata,
    )

    from senaite.trimeta.samplefields.security.revision import (
        apply_scientific_mutation,
    )

    print("===== UNMIGRATED LEDGER PROTECTION =====")

    for sample, before in original:

        analysis = resolve_sample_analyses(sample)[0]
        unit = analysis.getUnit()
        target_unit = "g/L" if unit == "mg/L" else "mg/L"

        operations = (
            lambda: check_existing_result_metadata(
                analysis, "Unit", target_unit
            ),
            lambda: apply_scientific_mutation(
                sample,
                lambda: analysis.setUnit(target_unit),
            ),
        )

        for operation in operations:

            try:
                operation()
            except Unauthorized as exc:
                require(
                    "Scientific metadata migration required" in str(exc),
                    "Unexpected rejection: {}".format(exc),
                )
            else:
                raise RuntimeError("Unmigrated metadata mutation accepted")

            require(
                analysis.getUnit() == unit,
                "Scientific unit changed",
            )

            require(
                read_ledger(sample) == before,
                "Scientific ledger changed",
            )

        print("[PASS] Unmigrated ledger protected: {}".format(
            sample.getId()
        ))

    print("===== HISTORICAL METADATA MIGRATION =====")

    for sample, before in original:

        require(
            "metadata_lock_version" not in before,
            "Expected historical ledger",
        )

        require(
            migrate_metadata_locks(sample),
            "Migration not performed",
        )

        after = read_ledger(sample)

        require(
            after["metadata_lock_version"] == 1,
            "Missing migration version",
        )

        expected_locks = frozenset(
            capture_metadata_state(
                resolve_sample_analyses(sample)
            )
        )

        require(
            get_metadata_locks(after) == expected_locks,
            "Incomplete historical protection",
        )

        for key in before:

            if key == "result_metadata_locks":
                continue

            require(
                after[key] == before[key],
                "Historical evidence changed: {}".format(key),
            )

        capture_revision(sample)

        require(
            not migrate_metadata_locks(sample),
            "Migration is not idempotent",
        )

        require(
            read_ledger(sample) == after,
            "Repeated migration modified ledger",
        )

        print("[PASS] Historical ledger migrated: {}".format(
            sample.getId()
        ))

    print("[PASS] Historical analysis locks initialized")
    print("[PASS] Original scientific evidence preserved")
    print("[PASS] Migration is idempotent")

    checkpoint.rollback()

    for sample, before in original:

        require(
            read_ledger(sample) == before,
            "Historical migration rollback failed",
        )

    print("[PASS] Complete migration rollback")
    print("[PASS] Historical migration qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

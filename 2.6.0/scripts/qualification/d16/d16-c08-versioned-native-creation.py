import json
import inspect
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
from senaite.trimeta.samplefields.browser.sample_submit import (
    TrimetaSampleSubmitView,
)
from senaite.trimeta.samplefields.tests.utils import (
    create_client,
    create_sampletype,
)
from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    analysis_graph_fingerprint,
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def find_container(site, portal_type):
    candidates = []

    for root in (site.setup, site.bika_setup):
        for obj in root.objectValues():
            allowed = getattr(obj, "allowedContentTypes", None)

            if not callable(allowed):
                continue

            types = [fti.getId() for fti in allowed()]

            if portal_type in types:
                candidates.append(obj)

    require(
        len(candidates) == 1,
        "Expected one container for {}: {}".format(
            portal_type,
            [obj.getPhysicalPath() for obj in candidates],
        ),
    )

    return candidates[0]


try:
    if getattr(app, "REQUEST", None) is None:
        app = makerequest(app)

    site = app["d16-qualification"]

    setSite(site)

    request = site.REQUEST
    setRequest(request)

    alsoProvides(request, ISenaiteTrimetaLayer)

    admin = app.acl_users.getUserById("d16_admin")

    require(admin is not None, "Missing test administrator")

    newSecurityManager(
        None,
        admin.__of__(app.acl_users),
    )

    checkpoint = transaction.savepoint(optimistic=True)

    print("===== CREATE VERSIONED SCIENTIFIC FIXTURES =====")

    client = create_client(
        site,
        name="D16 Scientific Client",
        client_id="D16NEW",
    )

    sampletype = create_sampletype(
        site,
        title="D16 Scientific Sample",
        prefix="D16N",
    )

    print("[PASS] Client and sample type created")

    print("===== NATIVE SERVICE FACTORY =====")

    require(
        callable(getattr(api, "create", None)),
        "Native api.create unavailable",
    )

    print(inspect.getargspec(api.create))

    category_folder = find_container(
        site, "AnalysisCategory"
    )

    category = api.create(
        category_folder,
        "AnalysisCategory",
        title="D16 Scientific Category",
    )

    service_folder = find_container(
        site, "AnalysisService"
    )

    service = api.create(
        service_folder,
        "AnalysisService",
        title="D16 Scientific Analysis",
        Keyword="D16NEW",
        Category=api.get_uid(category),
    )

    service.reindexObject()

    require(
        service.portal_type == "AnalysisService",
        "Invalid analysis service",
    )

    service_uid = api.get_uid(service)

    print("Service UID: {}".format(service_uid))
    print("Service keyword: {}".format(service.getKeyword()))

    require(
        len(site.senaite_catalog_setup(UID=service_uid)) == 1,
        "Service catalog entry missing",
    )

    print("[PASS] Real analysis service created and indexed")

    print("===== RESOLVE REGISTERED TRIMETA VIEW =====")

    view = queryMultiAdapter(
        (site, request),
        name="ajax_ar_add",
    )

    require(
        isinstance(view, TrimetaSampleSubmitView),
        "Incorrect sample creation view: {}".format(type(view)),
    )

    print("[PASS] TrimetaSampleSubmitView resolved")

    print("===== CREATE TWO NATIVE SAMPLES =====")

    record = {
        "Client": api.get_uid(client),
        "SampleType": api.get_uid(sampletype),
        "SamplingDate": DateTime(),
        "Analyses": [service_uid],
        "NumSamples": 2,
    }

    samples = view.create_samples([record])

    require(len(samples) == 2, "Invalid sample count")

    print("[PASS] Two native samples created")

    print("===== VERIFY SCIENTIFIC LEDGERS =====")

    evidence = []

    for sample in samples:
        uid = object_uid(sample)
        analyses = resolve_sample_analyses(sample)

        require(len(analyses) == 1, "Invalid analysis count")

        fingerprint = analysis_graph_fingerprint(analyses)

        ledger = read_ledger(sample)

        require(ledger is not None, "Missing scientific ledger")
        require(ledger["schema"] == 1, "Invalid ledger schema")

        require(
            ledger.get("metadata_lock_version") == 1,
            "Missing metadata lock version",
        )

        require(
            ledger.get("result_metadata_locks") == (),
            "Unexpected initial metadata locks",
        )

        print("[PASS] New versioned scientific ledger")
        print("[PASS] No initial result locks")

        require(
            ledger["snapshot"] == (uid, 1, fingerprint),
            "Incorrect initial scientific snapshot",
        )

        require(
            len(ledger["revisions"]) == 1,
            "Invalid initial revision count",
        )

        revision = ledger["revisions"][0]

        require(
            revision["actor_id"] == "d16_admin",
            "Incorrect scientific contributor",
        )

        require(
            revision["reason"] == "initialize",
            "Incorrect initialization reason",
        )

        require(
            ledger["approvals"] == (),
            "Unexpected scientific approval",
        )

        require(
            len(site.senaite_catalog_sample(UID=uid)) == 1,
            "Missing sample catalog entry",
        )

        analysis_uid = object_uid(analyses[0])

        require(
            len(site.senaite_catalog_analysis(
                UID=analysis_uid
            )) == 1,
            "Missing analysis catalog entry",
        )

        evidence.append({
            "sample_uid": uid,
            "analysis_uid": analysis_uid,
            "fingerprint": fingerprint,
        })

        print("Sample: {}".format(sample.getId()))
        print("Sample UID: {}".format(uid))
        print("Analysis UID: {}".format(analysis_uid))
        print("Revision: {}".format(ledger["snapshot"][1]))
        print("Fingerprint: {}".format(fingerprint))
        print("Actor: {}".format(revision["actor_id"]))

        print("[PASS] Scientific ledger and native catalogs")

    require(
        evidence[0]["sample_uid"] != evidence[1]["sample_uid"],
        "Duplicate sample identity",
    )

    require(
        evidence[0]["analysis_uid"] != evidence[1]["analysis_uid"],
        "Duplicate analysis identity",
    )


    from AccessControl import Unauthorized

    from senaite.trimeta.samplefields.security.ledger import (
        get_metadata_locks,
    )

    from senaite.trimeta.samplefields.security.revision import (
        apply_scientific_mutation,
        capture_revision,
    )

    print("===== NEW SCIENTIFIC METADATA LIFECYCLE =====")

    sample = samples[0]
    analysis = resolve_sample_analyses(sample)[0]
    analysis_uid = object_uid(analysis)

    unit = "g/L" if analysis.getUnit() == "mg/L" else "mg/L"

    apply_scientific_mutation(
        sample,
        lambda: analysis.setUnit(unit),
    )

    require(analysis.getUnit() == unit, "Unit mutation failed")

    require(
        get_metadata_locks(read_ledger(sample)) == frozenset(),
        "Premature scientific lock",
    )

    print("[PASS] Metadata editable before first result")

    apply_scientific_mutation(
        sample,
        lambda: analysis.setResult("0"),
    )

    require(
        analysis_uid in get_metadata_locks(read_ledger(sample)),
        "Missing first result lock",
    )

    print("[PASS] First result activates persistent lock")

    apply_scientific_mutation(
        sample,
        lambda: analysis.setResult(""),
    )

    require(
        analysis.getResult() in (None, ""),
        "Result clearing failed",
    )

    before = read_ledger(sample)

    require(
        analysis_uid in get_metadata_locks(before),
        "Persistent lock lost",
    )

    next_unit = "g/L" if unit == "mg/L" else "mg/L"

    try:
        apply_scientific_mutation(
            sample,
            lambda: analysis.setUnit(next_unit),
        )
    except Unauthorized as exc:
        require(
            "Scientific metadata locked by existing result" in str(exc),
            "Unexpected rejection: {}".format(exc),
        )
    else:
        raise RuntimeError("Scientific metadata lock bypassed")

    require(analysis.getUnit() == unit, "Scientific unit changed")
    require(read_ledger(sample) == before, "Scientific ledger changed")

    print("[PASS] Metadata protected after result clearing")

    capture_revision(sample)

    require(
        get_metadata_locks(read_ledger(samples[1])) == frozenset(),
        "Unrelated sample locked",
    )

    print("[PASS] Scientific fingerprint verified")
    print("[PASS] Unrelated sample preserved")

    checkpoint.rollback()

    for item in evidence:

        require(
            not site.senaite_catalog_sample(UID=item["sample_uid"]),
            "Temporary sample not removed",
        )

        require(
            not site.senaite_catalog_analysis(UID=item["analysis_uid"]),
            "Temporary analysis not removed",
        )

    transaction.abort()

    print("[PASS] Complete native creation rollback")
    print("[PASS] New versioned ledger qualification completed")


except Exception:
    transaction.abort()
    raise

finally:
    setRequest(None)
    setSite(None)

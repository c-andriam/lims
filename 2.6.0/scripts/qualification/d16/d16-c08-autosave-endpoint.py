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



    from decimal import Decimal

    from bika.lims.utils.analysisrequest import (
        create_analysisrequest,
        receive_sample,
    )

    from senaite.trimeta.samplefields.defaults import (
        setup_dynamic_calculation,
    )

    from senaite.trimeta.samplefields.browser import (
        repetitions as repetitions_view,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        collect_calculation,
    )

    site.setupCurrentSkin(request)

    original_ledger = read_ledger(primary)

    print("===== CREATE REPETITIONS FIXTURE =====")

    calculation = setup_dynamic_calculation(site)

    require(
        calculation is not None,
        "Dynamic calculation unavailable",
    )

    calculation_before = collect_calculation(calculation)

    record = make_record()

    record.pop("NumSamples", None)

    service = api.get_object(record["Analyses"][0])

    service.setCalculation(calculation)
    service.reindexObject()

    sample = create_analysisrequest(
        client,
        request,
        record,
    )

    receive_sample(sample)

    analyses = resolve_sample_analyses(sample)

    require(
        len(analyses) == 1,
        "Unexpected scientific scope",
    )

    analysis = analyses[0]

    initial = read_ledger(sample)

    require(
        initial is not None,
        "Missing initial scientific ledger",
    )

    require(
        initial["snapshot"][2] ==
        protected_scientific_snapshot(sample)[2],
        "Initial scientific fingerprint mismatch",
    )

    require(
        repetitions_view.can_edit(analysis, request),
        "Native repetitions permissions not granted",
    )

    view = repetitions_view.RepetitionsView(
        analysis,
        request,
    )

    print("[PASS] Native repetitions fixture created")
    print("[PASS] Initial scientific evidence valid")
    print("[PASS] Native edit permissions confirmed")



    from plone.protect.authenticator import createToken

    from senaite.trimeta.samplefields.browser.repetition_autosave import (
        RepetitionAutosaveView,
        autosave_revision,
        values_of,
    )

    request.form["revision"] = repetitions_view.revision(analysis)
    view.values = ["12", "15", "18"]
    view.save()

    request.set("REQUEST_METHOD", "POST")

    endpoint = queryMultiAdapter(
        (analysis, request),
        name="trimeta-repetition-autosave",
    )

    require(
        isinstance(endpoint, RepetitionAutosaveView),
        "Incorrect autosave endpoint",
    )

    def save(key, value, token):
        request.form.clear()
        request.form.update({
            "_authenticator": createToken(),
            "keyword": key,
            "value": value,
            "revision": token,
        })

        payload = json.loads(endpoint())
        return request.response.getStatus(), payload

    initial = read_ledger(sample)
    token = autosave_revision(analysis)

    print("===== A: AUTHORIZED AUTOSAVE =====")

    status, payload = save("R3", "21", token)

    require(status == 200, "Unexpected HTTP status: {}".format(status))
    require(payload["saved"] is True, "Autosave failed")
    require(payload["values"]["R3"] == "21", "Incorrect measurement")
    require(Decimal(str(payload["result"])) == Decimal("16"),
            "Incorrect result")

    after = read_ledger(sample)

    require(
        after["snapshot"][1] == initial["snapshot"][1] + 1,
        "Missing scientific revision",
    )

    current = payload["revision"]

    require(current == autosave_revision(analysis),
            "Incorrect response revision")

    print("[PASS] Authorized autosave")
    print("[PASS] JSON confirmation and scientific revision")

    print("===== B: IDENTICAL AUTOSAVE =====")

    status, payload = save("R3", "21", current)

    require(status == 200 and payload["saved"] is True,
            "Identical autosave failed")
    require(read_ledger(sample) == after,
            "Duplicate scientific revision")

    print("[PASS] Idempotent autosave")

    print("===== C: STALE REVISION =====")

    status, payload = save("R3", "24", token)

    require(status == 409 and payload["saved"] is False,
            "Stale revision accepted")
    require(read_ledger(sample) == after,
            "Ledger changed")

    print("[PASS] Stale revision refused")

    print("===== D: UNKNOWN REPETITION =====")

    status, payload = save("R4", "30", current)

    require(status == 409 and payload["saved"] is False,
            "Unknown repetition accepted")
    require(read_ledger(sample) == after,
            "Ledger changed")

    print("[PASS] Unknown repetition refused")

    print("===== E: LATE RESPONSE FAILURE =====")

    original_response = endpoint.response

    def fail_response(*args, **kwargs):
        raise RuntimeError("Injected response failure")

    endpoint.response = fail_response

    try:
        try:
            save("R3", "24", current)
        except RuntimeError as exc:
            require(str(exc) == "Injected response failure",
                    "Unexpected exception")
        else:
            raise RuntimeError("Expected response failure missing")
    finally:
        endpoint.response = original_response

    require(values_of(analysis)["R3"] == "21",
            "Measurement rollback failed")
    require(Decimal(str(analysis.getResult())) == Decimal("16"),
            "Result rollback failed")
    require(read_ledger(sample) == after,
            "Scientific rollback failed")
    require(
        protected_scientific_snapshot(sample)[2] == after["snapshot"][2],
        "Scientific fingerprint mismatch",
    )

    print("[PASS] Late response failure rolled back")
    print("[PASS] Measurements, result and ledger preserved")
    print("[PASS] Autosave endpoint qualification completed")


finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C07 qualification data aborted")

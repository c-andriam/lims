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
    from senaite.trimeta.samplefields import analysts
    from senaite.trimeta.samplefields.browser import analyst as module

    contacts = analysts.eligible_analysts()

    if not contacts:
        from uuid import uuid4

        username = "d16_analyst_" + uuid4().hex[:8]

        site.portal_membership.addMember(
            username,
            uuid4().hex,
            ["Analyst"],
            [],
        )

        folder = None

        for path in (
            "setup/labcontacts",
            "bika_setup/bika_labcontacts",
        ):
            folder = site.unrestrictedTraverse(path, None)

            if folder is not None:
                break

        require(folder is not None, "LabContact folder unavailable")

        contact = api.create(
            folder,
            "LabContact",
            title="D16 Qualification Analyst",
        )

        contact.setUsername(username)
        contact.reindexObject()

        contacts = analysts.eligible_analysts()

    require(bool(contacts), "No eligible analyst")

    field = analysis.getField(analysts.FIELD)
    selected = api.get_uid(contacts[0])

    require(not field.getRaw(analysis), "Unexpected initial assignment")
    require(analysts.can_assign(analysis), "Assignment forbidden")

    baseline = read_ledger(sample)
    native_analyst = analysis.getAnalyst()

    request.set("REQUEST_METHOD", "POST")

    def assign(value, token):
        request.form.clear()
        request.form.update({
            "_authenticator": createToken(),
            "trimeta_inline": "1",
            "lab_analyst": value,
            "revision": token,
        })

        endpoint = queryMultiAdapter(
            (analysis, request),
            name="trimeta-assign-analyst",
        )

        require(endpoint is not None, "Missing assignment endpoint")

        return json.loads(endpoint())

    def verify_integrity():
        require(read_ledger(sample) == baseline,
                "Scientific ledger modified")
        require(
            protected_scientific_snapshot(sample)[2]
            == baseline["snapshot"][2],
            "Scientific fingerprint modified",
        )
        require(analysis.getAnalyst() == native_analyst,
                "Native workflow analyst modified")


    from AccessControl import Unauthorized
    from AccessControl.SecurityManagement import (
        getSecurityManager, setSecurityManager,
    )
    from AccessControl.SpecialUsers import nobody
    from zExceptions import Forbidden

    from senaite.trimeta.samplefields.browser.repetition_autosave import (
        autosave_revision, values_of,
    )

    request.form["revision"] = repetitions_view.revision(analysis)
    view.values = ["12", "15", "18"]
    view.save()

    baseline = read_ledger(sample)
    measurements = values_of(analysis)

    def verify():
        verify_integrity()
        require(values_of(analysis) == measurements,
                "Measurements modified")
        require(not field.getRaw(analysis),
                "Assignment modified")

    def invoke(name, data, csrf):
        request.form.clear()
        request.form.update(data)
        request.form["_authenticator"] = csrf

        endpoint = queryMultiAdapter(
            (analysis, request), name=name,
        )

        require(endpoint is not None, "Missing endpoint")
        return endpoint()

    endpoints = [
        ("trimeta-repetition-autosave", {
            "keyword": "R3",
            "value": "21",
            "revision": autosave_revision(analysis),
        }),
        ("trimeta-assign-analyst", {
            "trimeta_inline": "1",
            "lab_analyst": selected,
            "revision": analysts.revision(analysis),
        }),
    ]

    print("===== A: INVALID CSRF =====")

    for name, data in endpoints:
        try:
            invoke(name, data, "invalid-token")
        except (Unauthorized, Forbidden):
            print("[PASS] Invalid CSRF refused: " + name)
        else:
            raise RuntimeError("Invalid CSRF accepted: " + name)

        verify()

    print("===== B: ANONYMOUS ACCESS =====")

    manager = getSecurityManager()

    for name, data in endpoints:
        try:
            newSecurityManager(None, nobody)

            try:
                invoke(name, data, createToken())
            except (Unauthorized, Forbidden):
                print("[PASS] Anonymous access refused: " + name)
            else:
                raise RuntimeError("Anonymous access accepted")
        finally:
            setSecurityManager(manager)

        verify()

    print("===== C: UNTRACKED SCIENTIFIC DATA =====")

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        analysis.setInterimValue("R3", "99")

        endpoints[0][1]["revision"] = autosave_revision(analysis)

        for name, data in endpoints:
            payload = json.loads(
                invoke(name, data, createToken())
            )

            require(payload["saved"] is False,
                    "Untracked scientific data accepted")

            require(
                "Untracked scientific modification" in payload["error"],
                repr(payload),
            )

            require(read_ledger(sample) == baseline,
                    "Scientific ledger modified")

            print("[PASS] Untracked modification refused: " + name)

    finally:
        checkpoint.rollback()

    verify()

    print("[PASS] Scientific integrity preserved")
    print("[PASS] Endpoint security qualification completed")


finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] C07 qualification data aborted")

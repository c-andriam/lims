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


    import uuid

    from AccessControl import getSecurityManager
    from AccessControl.SpecialUsers import nobody
    from zope.component import getUtility
    from zope.security.interfaces import IPermission

    from senaite.core.permissions import AddAnalysis

    from senaite.trimeta.samplefields.security.lifecycle import (
        authenticated_actor,
        verify_created_sample,
    )

    add_sample_permission = getUtility(
        IPermission,
        name="senaite.core.permissions.AddAnalysisRequest",
    ).title

    print("===== NATIVE PERMISSIONS =====")

    print("Sample creation: {}".format(
        add_sample_permission
    ))

    print("Analysis creation: {}".format(
        AddAnalysis
    ))

    print("===== AVAILABLE NATIVE ROLES =====")

    available_roles = frozenset(site.valid_roles())

    print(sorted(available_roles))

    administrator = admin.__of__(app.acl_users)

    candidates = (
        "LabClerk",
        "Analyst",
        "LabManager",
        "Sampler",
    )

    selected = None

    for role in candidates:

        if role not in available_roles:
            continue

        newSecurityManager(None, administrator)

        user_id = "d16_operator_" + uuid.uuid4().hex[:10]

        site.portal_membership.addMember(
            user_id,
            uuid.uuid4().hex,
            [role],
            [],
        )

        user = site.acl_users.getUserById(user_id)

        require(
            user is not None,
            "Native operator creation failed",
        )

        user = user.__of__(site.acl_users)

        newSecurityManager(None, user)

        manager = getSecurityManager()

        roles = frozenset(
            user.getRolesInContext(client)
        )

        require(
            not roles.intersection(
                ("Manager", "Site Administrator")
            ),
            "Operator has administrative privileges",
        )

        sample_allowed = bool(
            manager.checkPermission(
                add_sample_permission, client
            )
        )

        analysis_allowed = bool(
            manager.checkPermission(
                AddAnalysis, client
            )
        )

        print("===== ROLE QUALIFICATION =====")
        print("Role: {}".format(role))
        print("Effective roles: {}".format(sorted(roles)))
        print("Native sample creation: {}".format(sample_allowed))
        print("Native analysis creation: {}".format(analysis_allowed))

        if sample_allowed and analysis_allowed:
            selected = (role, user_id, user)
            break

    require(
        selected is not None,
        "No qualified non-administrative creation role found",
    )

    role, user_id, user = selected

    newSecurityManager(None, user)

    require(
        authenticated_actor(
            getSecurityManager(), client
        ) == user_id,
        "Incorrect authenticated operator",
    )

    print("===== REAL OPERATOR CREATION =====")

    print("Selected role: {}".format(role))
    print("Authenticated user: {}".format(user_id))

    operator_view = queryMultiAdapter(
        (client, request),
        name="ajax_ar_add",
    )

    require(
        isinstance(operator_view, TrimetaSampleSubmitView),
        "Incorrect operator creation view",
    )

    samples = operator_view.create_samples([
        make_record(),
    ])

    require(len(samples) == 1, "Operator creation failed")

    sample = samples[0]

    record = read_ledger(sample)

    require(record is not None, "Missing scientific ledger")

    require(
        record["snapshot"][1] == 1,
        "Incorrect initial scientific revision",
    )

    require(
        record["revisions"][0]["actor_id"] == user_id,
        "Incorrect scientific contributor",
    )

    require(
        record["approvals"] == (),
        "Unexpected scientific approval",
    )

    require(
        record.get("technical_verifications", ()) == (),
        "Unexpected scientific verification",
    )

    verify_created_sample(
        sample,
        getSecurityManager(),
    )

    print("[PASS] Native operator created sample")
    print("[PASS] Correct scientific contributor recorded")
    print("[PASS] No administrative role required")
    print("[PASS] No automatic verification or approval")

    print("Sample: {}".format(sample.getId()))
    print("Contributor: {}".format(
        record["revisions"][0]["actor_id"]
    ))

    print("===== INCORRECT ACTOR CONTROL =====")

    newSecurityManager(None, administrator)

    try:
        verify_created_sample(
            sample,
            getSecurityManager(),
        )

    except ValueError as exc:
        require(
            str(exc) == "Invalid initial scientific provenance",
            "Unexpected actor rejection reason",
        )

        print("[PASS] Incorrect actor rejected")

    else:
        raise RuntimeError("Incorrect actor accepted")

    require(
        read_ledger(sample) == record,
        "Scientific provenance changed",
    )

    print("===== ANONYMOUS IDENTITY CONTROL =====")

    newSecurityManager(None, nobody)

    try:
        authenticated_actor(
            getSecurityManager(), sample
        )

    except ValueError:
        print("[PASS] Anonymous scientific identity rejected")

    else:
        raise RuntimeError("Anonymous identity accepted")

    newSecurityManager(None, administrator)

    require(
        read_ledger(sample) == record,
        "Scientific provenance modified",
    )

    print("[PASS] Original scientific contributor preserved")

    print("===== FINAL OPERATOR QUALIFICATION =====")
    print("[PASS] Non-administrative scientific creation qualified")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All operator qualification data aborted")

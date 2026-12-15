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

    from bika.lims.interfaces import IAnalysisRequestRetest
    from bika.lims.utils import changeWorkflowState

    from bika.lims.utils.analysisrequest import (
        create_retest as create_sample_retest,
        receive_sample,
    )

    from bika.lims.utils.analysis import (
        create_retest as create_analysis_retest,
    )

    from senaite.core.workflow import SAMPLE_WORKFLOW

    from Products.Archetypes.event import ObjectInitializedEvent

    from senaite.trimeta.samplefields.security.creation import (
        on_sample_initialized,
    )

    from senaite.trimeta.samplefields.security.snapshot import (
        analysis_graph_fingerprint,
    )

    source_ledger = read_ledger(primary)

    require(
        source_ledger is not None,
        "Missing source scientific ledger",
    )

    mode = os.environ["D16_RETEST_MODE"]

    if mode == "sample":

        print("===== NATIVE SAMPLE RETEST =====")

        # Prepare the isolated fixture without invoking publication.
        changeWorkflowState(
            primary,
            SAMPLE_WORKFLOW,
            "invalid",
            trigger_events=False,
        )

        require(
            primary.isInvalid(),
            "Source fixture is not invalid",
        )

        retest = create_sample_retest(primary)

        require(
            retest is not None,
            "Native sample retest failed",
        )

        require(
            api.get_uid(retest) != primary_uid,
            "Retest reused source UID",
        )

        require(
            IAnalysisRequestRetest.providedBy(retest),
            "Missing native retest marker",
        )

        require(
            api.get_uid(retest.getInvalidated()) == primary_uid,
            "Invalid retest provenance",
        )

        analyses = [
            item for item in retest.objectValues()
            if item.portal_type == "Analysis"
        ]

        require(
            len(analyses) == 1,
            "Native retest analysis missing",
        )

        require(
            read_ledger(retest) is None,
            "Retest received artificial scientific provenance",
        )

        print("Source: {}".format(primary.getId()))
        print("Retest: {}".format(retest.getId()))

        print("[PASS] Native sample retest created")
        print("[PASS] Native source relationship preserved")
        print("[PASS] No artificial scientific ledger")

        print("===== RETEST INITIALIZATION EVENT CONTROL =====")

        on_sample_initialized(
            retest,
            ObjectInitializedEvent(retest),
        )

        require(
            read_ledger(retest) is None,
            "Retest event fabricated scientific provenance",
        )

        print("[PASS] Retest initialization event ignored")

    elif mode == "analysis":

        print("===== NATIVE ANALYSIS RETEST =====")


        print("===== PLONE SKIN DIAGNOSTIC =====")

        import inspect

        skins = site.portal_skins

        default_skin = skins.getDefaultSkin()

        print("Default skin: {}".format(default_skin))
        print("Request type: {}".format(type(request)))

        original = resolve_sample_analyses(primary)[0]

        print("Guard before skin initialization: {}".format(
            callable(getattr(original, "guard_handler", None))
        ))

        print("===== INITIALIZE NATIVE PLONE SKIN =====")

        require(
            callable(getattr(site, "setupCurrentSkin", None)),
            "Native skin setup unavailable",
        )

        print(inspect.getargspec(site.setupCurrentSkin))

        site.setupCurrentSkin(request)

        original = resolve_sample_analyses(primary)[0]

        if not callable(getattr(
            original, "guard_handler", None
        )):

            print("===== SELECT DEFAULT SKIN =====")

            site.changeSkin(default_skin, request)

        print("===== VERIFY NATIVE GUARD ACQUISITION =====")

        for label, context in (
            ("Site", site),
            ("Sample", primary),
            ("Analysis", original),
        ):

            guard = getattr(context, "guard_handler", None)

            print("{} guard: {}".format(
                label,
                callable(guard),
            ))

            if guard is not None:
                print("Guard type: {}".format(type(guard)))

        require(
            callable(getattr(original, "guard_handler", None)),
            "Native analysis guard remains unavailable",
        )

        print("[PASS] Native workflow guard available")

        receive_sample(primary)

        original = resolve_sample_analyses(primary)[0]

        before = analysis_graph_fingerprint(
            resolve_sample_analyses(primary)
        )

        retest = create_analysis_retest(original)

        require(
            retest is not None,
            "Native analysis retest failed",
        )

        require(
            api.get_uid(retest) != api.get_uid(original),
            "Retest reused original analysis UID",
        )

        require(
            api.get_uid(retest.getRetestOf()) ==
            api.get_uid(original),
            "Retest source relationship missing",
        )

        analyses = resolve_sample_analyses(primary)

        require(
            len(analyses) == 2,
            "Retest scientific scope incomplete",
        )

        after = analysis_graph_fingerprint(analyses)

        require(
            before != after,
            "Retest did not invalidate scientific fingerprint",
        )


        print("Original analysis state: {}".format(
            api.get_workflow_status_of(original)
        ))

        print("Retest analysis state: {}".format(
            api.get_workflow_status_of(retest)
        ))

        print("Parent sample state: {}".format(
            api.get_workflow_status_of(primary)
        ))

        print("Retest transaction doomed: {}".format(
            transaction.get().isDoomed()
        ))

        print("[PASS] Native analysis retest created")
        print("[PASS] Retest relationship preserved")
        print("[PASS] Scientific fingerprint changed")

    else:
        raise RuntimeError("Unknown retest mode")

    require(
        read_ledger(primary) == source_ledger,
        "Original scientific history unexpectedly modified",
    )

    print("[PASS] Original scientific history preserved")
    print("[PASS] Retest qualification completed")

finally:
    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All retest qualification data aborted")

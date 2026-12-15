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



    from AccessControl import Unauthorized
    from Acquisition import aq_base

    from bika.lims.interfaces import (
        IWorksheetFolder,
        IWorkflowActionAdapter,
        ISubmitted,
    )

    from bika.lims.utils.analysisrequest import receive_sample

    from zope.component import queryMultiAdapter

    from senaite.trimeta.samplefields.security.submit import (
        TrimetaSubmitAdapter,
    )

    from senaite.trimeta.samplefields.security.revision import (
        protected_scientific_snapshot,
    )

    site.setupCurrentSkin(request)

    print("===== PREPARE NATIVE WORKSHEET FIXTURE =====")

    samples = sorted(
        [
            item for item in client.objectValues()
            if item.portal_type == "AnalysisRequest"
        ],
        key=lambda item: item.getId(),
    )

    require(len(samples) == 2, "Unexpected sample count")

    for sample in samples:
        receive_sample(sample)

    analyses = [
        resolve_sample_analyses(sample)[0]
        for sample in samples
    ]

    a, b = analyses

    initial_ledgers = tuple(
        read_ledger(sample)
        for sample in samples
    )

    folders = [
        item for item in site.objectValues()
        if IWorksheetFolder.providedBy(item)
    ]

    require(
        len(folders) == 1,
        "Worksheet folder not uniquely resolved",
    )

    worksheet = api.create(folders[0], "Worksheet")

    request["ws_uid"] = api.get_uid(worksheet)

    worksheet.addAnalyses(analyses)

    for analysis in analyses:

        require(
            analysis.getWorksheet() is not None,
            "Native worksheet assignment missing",
        )

        require(
            aq_base(analysis.getWorksheet())
            is aq_base(worksheet),
            "Incorrect worksheet assignment",
        )

        require(
            api.get_workflow_status_of(analysis) == "assigned",
            "Analysis not assigned",
        )

    print("Worksheet: {}".format(worksheet.getId()))

    for analysis in analyses:
        print("Assigned analysis: {}".format(
            api.get_uid(analysis)
        ))

    require(
        tuple(read_ledger(sample) for sample in samples)
        == initial_ledgers,
        "Assignment modified scientific history",
    )

    print("[PASS] Native worksheet fixture created")
    print("[PASS] Two distinct samples assigned")


    import inspect
    import traceback

    from ZPublisher.HTTPRequest import HTTPRequest

    from senaite.app.listing.ajax import AjaxListingView

    from senaite.trimeta.samplefields.interfaces import (
        ISenaiteTrimetaLayer,
    )

    from senaite.trimeta.samplefields.security.ledger import (
        read_ledger,
    )

    from plone.protect import CheckAuthenticator
    from plone.protect.authenticator import createToken

    require(
        ISenaiteTrimetaLayer.providedBy(request),
        "Trimeta request layer missing",
    )

    print("[PASS] Trimeta request layer confirmed")

    print("Request class: {}".format(
        request.__class__
    ))

    print("Real HTTPRequest: {}".format(
        isinstance(request, HTTPRequest)
    ))

    targets = (
        (
            primary,
            (
                ("table_lab_analyses", True),
                ("table_field_analyses", True),
                ("table_qc_analyses", True),
            ),
        ),
        (
            worksheet,
            (
                ("manage_results", False),
                ("analyses_classic_view", True),
                ("analyses_transposed_view", True),
            ),
        ),
    )

    methods = (
        "__call__",
        "publishTraverse",
        "handle_subpath",
        "set_field",
        "ajax_set_fields",
        "ajax_on_change",
        "ajax_do_action_for",
        "get_folderitems",
        "notify_edited",
    )

    failures = []

    resolved_count = 0

    for context, names in targets:

        for name, expect_listing in names:

            print("===== {} / {} =====".format(
                context.portal_type, name
            ))

            checkpoint = transaction.savepoint(
                optimistic=True
            )

            try:

                resolved = queryMultiAdapter(
                    (context, request),
                    name=name,
                )

                require(
                    resolved is not None,
                    "Registered view not resolved",
                )

                cls = resolved.__class__

                bases = inspect.getmro(cls)

                print("Resolved class: {}.{}".format(
                    cls.__module__,
                    cls.__name__,
                ))

                is_listing = isinstance(
                    resolved, AjaxListingView
                )

                print("AJAX listing: {}".format(
                    is_listing
                ))

                if expect_listing:

                    require(
                        is_listing,
                        "Expected an AJAX listing",
                    )

                print("Inheritance:")

                for base in bases:

                    print("  {}.{}".format(
                        base.__module__,
                        base.__name__,
                    ))

                for method in methods:

                    owners = [
                        base for base in bases
                        if method in base.__dict__
                    ]

                    if not owners:
                        continue

                    owner = owners[0]

                    print("Method {}: {}.{}".format(
                        method,
                        owner.__module__,
                        owner.__name__,
                    ))

                columns = getattr(
                    resolved, "columns", {}
                )

                if isinstance(columns, dict):

                    for key, config in sorted(
                        columns.items()
                    ):

                        if not isinstance(config, dict):
                            continue

                        if (
                            config.get("ajax")
                            or config.get("on_change")
                            or config.get("autosave")
                        ):

                            print(
                                "Column {}: ajax={!r}, "
                                "autosave={!r}, on_change={!r}"
                                .format(
                                    key,
                                    config.get("ajax"),
                                    config.get("autosave"),
                                    config.get("on_change"),
                                )
                            )

                resolved_count += 1

                print("[PASS] View resolved: {}".format(
                    name
                ))

            except Exception:

                failures.append(name)

                traceback.print_exc()

            finally:

                checkpoint.rollback()

    print("===== RESOLUTION SUMMARY =====")

    print("Resolved views: {}/6".format(
        resolved_count
    ))

    print("Failed views: {!r}".format(
        failures
    ))

    require(
        not failures,
        "Targeted browser view resolution failed",
    )

    require(
        resolved_count == 6,
        "Incomplete targeted view resolution",
    )

    print("[PASS] All six target views resolved")

finally:

    transaction.abort()
    setRequest(None)
    setSite(None)

    print("[INFO] All HTTP inspection fixtures aborted")

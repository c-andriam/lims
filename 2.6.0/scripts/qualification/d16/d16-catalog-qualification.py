import transaction

from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest

from zope.component.hooks import setSite

from bika.lims import api

from senaite.trimeta.samplefields.tests.utils import (
    create_client,
    create_sampletype,
)

try:
    if getattr(app, "REQUEST", None) is None:
        app = makerequest(app)

    site = app["d16-qualification"]

    setSite(site)

    admin = app.acl_users.getUserById("d16_admin")

    if admin is None:
        raise RuntimeError("Missing qualification administrator")

    newSecurityManager(
        None,
        admin.__of__(app.acl_users),
    )

    print("===== CREATE REAL SENAITE OBJECTS =====")

    client = create_client(
        site,
        name="D16 Qualification Client",
        client_id="D16Q",
    )

    sampletype = create_sampletype(
        site,
        title="D16 Qualification Sample Type",
        prefix="D16Q",
    )

    print("[PASS] Native client created")
    print("[PASS] Native sample type created")

    print("===== VERIFY NATIVE UID CATALOG =====")

    catalog = api.get_tool("uid_catalog")

    for obj in (client, sampletype):
        uid = api.get_uid(obj)

        if not uid:
            raise RuntimeError("Object UID missing")

        print("Portal type: {}".format(obj.portal_type))
        print("UID: {}".format(uid))
        print("Path: {}".format(
            "/".join(obj.getPhysicalPath())
        ))

        brains = list(catalog(UID=uid))

        if len(brains) != 1:
            raise RuntimeError(
                "Expected one catalog entry, found {}".format(
                    len(brains)
                )
            )

        resolved = api.get_object(brains[0])

        if resolved.getPhysicalPath() != obj.getPhysicalPath():
            raise RuntimeError("Catalog resolved incorrect object")

        print("[PASS] Native catalog lookup")

    print("===== VERIFY SCIENTIFIC CATALOGS =====")

    for name in (
        "senaite_catalog_client",
        "senaite_catalog_setup",
        "senaite_catalog_sample",
        "senaite_catalog_analysis",
    ):
        catalog = api.get_tool(name)

        if catalog is None:
            raise RuntimeError(
                "Missing catalog: {}".format(name)
            )

        print("Catalog: {}".format(name))
        print("Indexes: {}".format(
            sorted(catalog.indexes())
        ))


    print("===== VERIFY EFFECTIVE CATALOG MAPPINGS =====")

    from senaite.core.catalog import get_catalogs_by_type

    expected = (
        ("Client", "senaite_catalog_client"),
        ("SampleType", "senaite_catalog_setup"),
        ("AnalysisService", "senaite_catalog_setup"),
        ("AnalysisRequest", "senaite_catalog_sample"),
        ("Analysis", "senaite_catalog_analysis"),
    )

    for portal_type, catalog_id in expected:
        mappings = get_catalogs_by_type(portal_type)

        print("{} -> {}".format(portal_type, mappings))

        if catalog_id not in mappings:
            raise RuntimeError(
                "Missing native mapping: " + portal_type
            )

    print("[PASS] Effective native catalog mappings")

    print("===== VERIFY SPECIALIZED CATALOG ENTRIES =====")

    for obj, catalog_id in (
        (client, "senaite_catalog_client"),
        (sampletype, "senaite_catalog_setup"),
    ):
        catalog = api.get_tool(catalog_id)
        uid = api.get_uid(obj)

        brains = list(catalog(UID=uid))

        if len(brains) != 1:
            raise RuntimeError(
                "Invalid specialized catalog entry: " + catalog_id
            )

        resolved = api.get_object(brains[0])

        if resolved.getPhysicalPath() != obj.getPhysicalPath():
            raise RuntimeError("Incorrect catalog object")

        print("[PASS] Specialized catalog: " + catalog_id)

    print("[PASS] Native object and catalog qualification")

finally:
    transaction.abort()
    setSite(None)

    print("[INFO] Qualification transaction aborted")

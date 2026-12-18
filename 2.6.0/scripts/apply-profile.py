# -*- coding: utf-8 -*-
"""Activation du profil sur l'instance arretee, via bin/instance run."""
import os
import transaction
from AccessControl.SecurityManagement import newSecurityManager
from Testing.makerequest import makerequest
from zope.component.hooks import setSite

PROFILE = "senaite.trimeta.samplefields:default"

def activate_extensions(site):
    """Use the pinned native profiles. Never overwrite an existing folder."""
    tool = site.portal_setup
    installer = site.portal_quickinstaller
    for package, folder_id, folder_type, types in (
            ("senaite.databox", "databoxes", "DataBoxFolder", ("DataBox",)),
            ("senaite.storage", "senaite_storage", "StorageRootFolder",
             ("StorageFacility", "StorageContainer", "StorageSamplesContainer",
              "StoragePosition"))):
        profile = package + ":default"
        expected = tuple(tool.getProfileInfo(profile)["version"].split("."))
        current = tool.getLastVersionForProfile(profile)
        folder = site.get(folder_id)
        if folder is not None and folder.portal_type != folder_type:
            raise RuntimeError("Emplacement deja occupe: " + folder_id)
        if current == "unknown":
            if folder is not None or installer.isProductInstalled(package):
                raise RuntimeError("Installation ambigue: " + package)
            installer.installProduct(package)
        elif current != expected:
            if tuple(map(int, current)) > tuple(map(int, expected)):
                raise RuntimeError("Retrogradation interdite: " + package)
            tool.upgradeProfile(profile)
        if (tool.getLastVersionForProfile(profile) != expected or
                not installer.isProductInstalled(package)):
            raise RuntimeError("Profil incomplet: " + profile)
        folder = site.get(folder_id)
        if folder is None or folder.portal_type != folder_type:
            raise RuntimeError("Dossier absent ou incorrect: " + folder_id)
        for name in (folder_type,) + types:
            if site.portal_types.getTypeInfo(name) is None:
                raise RuntimeError("Type absent: " + name)
        print("Profil actif: %s %r" % (profile, expected))
    from senaite.core.workflow import SAMPLE_WORKFLOW
    workflow = site.portal_workflow.getWorkflowById(SAMPLE_WORKFLOW)
    for transition in ("store", "recover"):
        if workflow is None or workflow.transitions.get(transition) is None:
            raise RuntimeError("Transition absente: " + transition)


app = makerequest(app)
user = app.acl_users.getUserById("admin")
if user is None:
    raise RuntimeError("Administrateur Zope introuvable")
newSecurityManager(None, user.__of__(app.acl_users))
site_id = os.environ.get("SITE", "senaite")
try:
    if site_id not in app.objectIds():
        if os.environ.get("REQUIRE_EXISTING_SITE") == "1":
            raise RuntimeError("Site existant introuvable; aucune creation autorisee")
        from Products.CMFPlone.factory import addPloneSite
        addPloneSite(app, site_id, title="SENAITE LIMS",
                     extension_ids=("senaite.lims:default",),
                     default_language="fr", portal_timezone="Indian/Antananarivo")
    site = app[site_id]
    setSite(site)
    tool = site.portal_setup
    version = tool.getLastVersionForProfile(PROFILE)
    print("Profil Trimeta avant installation: %r" % (version,))
    if version == "unknown":
        site.portal_quickinstaller.installProduct("senaite.trimeta.samplefields")
    else:
        tool.upgradeProfile(PROFILE)
    expected = tuple(tool.getProfileInfo(PROFILE)["version"].split("."))
    actual = tool.getLastVersionForProfile(PROFILE)
    if actual != expected:
        raise RuntimeError("Profil incomplet: %r, attendu %r" % (actual, expected))
    from senaite.trimeta.samplefields.catalog import CATALOGS
    for name, indexes, columns in CATALOGS:
        catalog = getattr(site, name)
        missing = set(i[0] for i in indexes) - set(catalog.indexes())
        missing.update(set(columns) - set(catalog.schema()))
        if missing:
            raise RuntimeError("Catalogue %s incomplet: %r" % (name, missing))
    activate_extensions(site)
    transaction.commit()
    print("Profil Trimeta actif: %r; catalogues verifies" % (actual,))
except Exception:
    transaction.abort()
    raise
finally:
    setSite(None)
    app.REQUEST.close()

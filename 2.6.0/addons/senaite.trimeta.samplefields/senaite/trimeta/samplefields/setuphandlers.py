# -*- coding: utf-8 -*-
"""
Installation du profil GenericSetup de l'add-on.

Appele par le post_handler declare dans configure.zcml. Deux
responsabilites:

1. creer les index et colonnes de catalogue declares dans catalog.py;
2. reindexer les echantillons deja saisis, sans quoi un index
   fraichement cree reste vide pour l'historique.

Toutes les operations sont idempotentes: reinstaller le profil ne
duplique rien et ne casse rien.
"""

import logging
import os

import transaction
from bika.lims import api
from plone import api as ploneapi
from senaite.core.api import catalog as capi

from senaite.trimeta.samplefields.catalog import CATALOGS
from senaite.core.catalog import SAMPLE_CATALOG, REPORT_CATALOG

logger = logging.getLogger("senaite.trimeta.samplefields")

PROFILE_ID = "profile-senaite.trimeta.samplefields:default"

# Nombre d'objets reindexes entre deux savepoints. Evite de faire
# gonfler la memoire sur une base de plusieurs milliers d'echantillons.
SAVEPOINT_EVERY = 100

# Gabarit COA du lot 4 (coa/templates/reports/COA-Trimeta.pt), tel qu'il
# apparait dans la liste que retourne senaite.impress.template.
# TemplateFinder -- prefixe par le "name" donne a notre <plone:static>
# dans coa/configure.zcml.
COA_TEMPLATE = u"senaite.trimeta.samplefields:COA-Trimeta.pt"
COA_EN_TEMPLATE = u"senaite.trimeta.samplefields:COA-Trimeta-EN.pt"

# Cle du registre Plone ou senaite.impress stocke la liste des gabarits
# *actifs*, proposes dans le selecteur de l'ecran de publication.
#
# Cette liste n'est PAS recalculee a chaque affichage: c'est une valeur
# enregistree une fois, au moment ou le profil senaite.impress:default a
# ete applique la premiere fois sur le site. Ajouter notre gabarit au
# repertoire de ressources (coa/configure.zcml) le rend *decouvrable*
# (visible dans Configuration > Impress > Available Templates) mais ne
# l'ajoute pas tout seul a cette liste enregistree -- constate sur
# l'instance de demonstration: le gabarit natif Default.pt s'affichait
# dans le selecteur, pas le notre, tant que ce qui suit n'existait pas.
IMPRESS_TEMPLATES_RECORD = "senaite.impress.templates"

# Gabarit preselectionne dans l'ecran de publication. La valeur d'usine
# est un gabarit Multi: publier plusieurs echantillons produit alors un
# seul PDF, rattache a chacun d'eux (demande D11 du document).
IMPRESS_DEFAULT_RECORD = "senaite.impress.default_template"
IMPRESS_FACTORY_DEFAULT = u"senaite.impress:MultiDefault.pt"

# Valeurs par defaut du laboratoire dans Configuration > Setup, onglet
# Accounting: {champ: (valeur voulue, valeurs d'usine remplacables)}.
#
# Seules les valeurs d'usine sont remplacees: un choix fait ensuite par
# le laboratoire dans l'ecran de configuration est conserve.
LAB_SETUP_DEFAULTS = {
    "Currency": ("MGA", ("", "EUR")),       # Ariary malgache (ISO 4217)
    "DefaultCountry": ("MG", ("",)),        # Madagascar (ISO 3166 alpha-2)
    # Virgule decimale sur les rapports (COA), usage francais. Affichage
    # seulement: la saisie des resultats (ResultsDecimalMark) n'est pas
    # modifiee.
    "DecimalMark": (",", (".",)),
}

# Logo de la barre d'outils SENAITE (fond sombre): version blanche du logo
# Trimeta Group. Source, en PNG d'origine de la meme image:
#   https://trimetagroup.com/wp-content/uploads/2024/08/
#   LOGO-GROUPE_BLANC-SANS-SINCE-RECTANGLE-180x92.png(.webp)
# Embarque dans l'add-on: l'affichage ne depend pas du site du groupe, et
# PNG plutot que WebP, que la chaine d'images Python 2 ne garantit pas.
SITE_LOGO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "setup_data", "logo-trimeta-groupe-blanc.png")
SITE_LOGO_CSS = "height:32px;"

# Premier jour de la semaine des calendriers: lundi (0), usage francais.
FIRST_WEEKDAY_RECORD = "plone.first_weekday"
FIRST_WEEKDAY = 0
# Valeurs d'usine remplacables: non renseigne, ou dimanche (6), que Plone
# pose lui-meme a la creation du site (constate sur l'instance).
FIRST_WEEKDAY_FACTORY = (None, 6)


def post_install(portal_setup):
    """Post-installation du profil `default`."""
    logger.info("senaite.trimeta.samplefields: post_install")
    portal = api.get_portal()
    added = setup_catalogs(portal)
    if added:
        # Seuls les catalogues reellement modifies sont reconstruits.
        for catalog_id, indexes in added.items():
            reindex_catalog(catalog_id, indexes)
    reindex_sample_search()
    reindex_report_search()
    register_coa_template()
    apply_defaults(portal)
    logger.info("senaite.trimeta.samplefields: post_install termine")


def apply_defaults(portal):
    """Pose la configuration que l'add-on livre en code (voir defaults.py).

    Chaque volet est isole: un echec sur l'un ne doit pas empecher les
    autres. Une installation reussie avec un reglage manquant se
    rattrape en rejouant l'etape; une installation interrompue a
    mi-chemin laisse un site dans un etat que personne ne sait decrire.
    """
    from senaite.trimeta.samplefields import defaults

    ensure_archetypes_edit_actions(portal)
    set_lab_defaults()
    set_first_weekday()
    set_site_logo()

    # D11 -- gabarit de publication unitaire par defaut.
    try:
        defaults.set_default_coa_template()
    except Exception:
        logger.exception("Gabarit COA par defaut: echec")

    # D9 -- calculs de moyenne sur repetitions.
    try:
        defaults.setup_repetitions(portal)
    except Exception:
        logger.exception("Calculs de repetitions: echec")

    # D7 -- role Analyst sur les comptes deja crees.
    try:
        defaults.grant_analyst_role(portal)
        from senaite.trimeta.samplefields.analysts import migrate_assignments
        migrate_assignments(portal)
    except Exception:
        logger.exception("Role Analyst: echec")

    # D6 -- onglet Maintenance sur la fiche equipement. senaite.core le
    # livre masque; la vue existe et fonctionne.
    try:
        defaults.show_instrument_maintenance_tab()
        from senaite.trimeta.samplefields.equipment_history import setup_history_actions
        setup_history_actions(portal)
    except Exception:
        logger.exception("Onglet Maintenance: echec")


def register_coa_template():
    """Ajoute le gabarit COA Trimeta a la liste des gabarits actifs.

    Idempotent: relire, ajouter seulement si absent, reecrire. N'efface
    jamais les gabarits deja choisis par le laboratoire.
    """
    try:
        templates = list(api.get_registry_record(
            IMPRESS_TEMPLATES_RECORD, default=[]) or [])
    except Exception:
        logger.warning(
            "senaite.trimeta.samplefields: registre %r introuvable "
            "(senaite.impress absent ou pas encore installe?) -- "
            "gabarit COA Trimeta non enregistre.",
            IMPRESS_TEMPLATES_RECORD)
        return
    updated = templates + [name for name in (COA_TEMPLATE, COA_EN_TEMPLATE)
                           if name not in templates]
    if updated != templates:
        ploneapi.portal.set_registry_record(IMPRESS_TEMPLATES_RECORD, updated)
        logger.info("Gabarits COA FR/EN enregistres")


def set_coa_as_default_template():
    """Preselectionne le gabarit COA Trimeta, s'il n'y a pas eu de choix.

    Ne remplace que la valeur d'usine: un gabarit par defaut choisi par
    le laboratoire dans Configuration > Impress est conserve.
    """
    current = api.get_registry_record(IMPRESS_DEFAULT_RECORD, default=None)
    if current not in (None, u"", IMPRESS_FACTORY_DEFAULT):
        logger.info("Gabarit par defaut %s conserve", current)
        return
    ploneapi.portal.set_registry_record(IMPRESS_DEFAULT_RECORD, COA_TEMPLATE)
    logger.info("Gabarit par defaut: %s -> %s", current, COA_TEMPLATE)


def unregister_coa_template():
    """Retire le gabarit COA Trimeta de la liste des gabarits actifs."""
    if api.get_registry_record(IMPRESS_DEFAULT_RECORD,
                               default=None) in (COA_TEMPLATE, COA_EN_TEMPLATE):
        ploneapi.portal.set_registry_record(IMPRESS_DEFAULT_RECORD,
                                            IMPRESS_FACTORY_DEFAULT)
    try:
        templates = list(api.get_registry_record(
            IMPRESS_TEMPLATES_RECORD, default=[]) or [])
    except Exception:
        return
    updated = [name for name in templates
               if name not in (COA_TEMPLATE, COA_EN_TEMPLATE)]
    if updated != templates:
        ploneapi.portal.set_registry_record(IMPRESS_TEMPLATES_RECORD, updated)


def post_uninstall(portal_setup):
    """Post-desinstallation: on retire index et colonnes.

    Les valeurs des champs restent stockees sur les echantillons; seule
    la vue catalogue disparait. Rien n'est perdu si l'add-on est
    reinstalle plus tard.
    """
    logger.info("senaite.trimeta.samplefields: post_uninstall")
    unregister_coa_template()

    # L'onglet Maintenance retrouve l'etat ou senaite.core le livre:
    # masque. Les taches de maintenance deja saisies sont conservees,
    # seule l'entree de barre disparait.
    from senaite.trimeta.samplefields import defaults
    from senaite.trimeta.samplefields.equipment_history import remove_history_actions
    try:
        remove_history_actions(api.get_portal())
        defaults.hide_instrument_maintenance_tab()
    except Exception:
        logger.exception("Remasquage de l'onglet Maintenance: echec")

    for catalog_id, indexes, columns in CATALOGS:
        catalog = capi.get_catalog(catalog_id)
        for index_id, _index_type, _attrs in indexes:
            if index_id in capi.get_indexes(catalog):
                capi.del_index(catalog, index_id)
        for column in columns:
            if column in capi.get_columns(catalog):
                capi.del_column(catalog, column)


def setup_catalogs(portal):
    """Cree les index et colonnes manquants.

    :returns: dict {catalog_id: [index_ids reellement crees]}

    Le dict ne retourne QUE des noms d'INDEX reels: c'est la liste passee
    telle quelle a `catalog_object(idxs=...)` dans reindex_catalog(), et
    Zope leve un KeyError si on lui donne un nom qui n'existe que comme
    colonne de metadonnees (`Catalog.getIndex()` cherche dans
    `self.indexes`, pas dans les colonnes). Une colonne fraichement
    ajoutee est tout de meme reindexee: `update_metadata=True` rafraichit
    TOUTES les colonnes d'un objet quel que soit le contenu de `idxs`,
    donc il suffit de declencher reindex_catalog() sur ce catalogue --
    inutile, et dangereux, d'y glisser le nom de la colonne.
    """
    created = {}
    for catalog_id, indexes, columns in CATALOGS:
        catalog = capi.get_catalog(catalog_id)
        existing_indexes = capi.get_indexes(catalog)
        existing_columns = capi.get_columns(catalog)

        new_indexes = []
        touched = False
        for index_id, index_type, indexed_attrs in indexes:
            if index_id in existing_indexes:
                logger.info("Index %s deja present dans %s",
                            index_id, catalog_id)
                continue
            capi.add_index(catalog, index_id, index_type,
                           indexed_attrs=indexed_attrs)
            new_indexes.append(index_id)
            touched = True
            logger.info("Index %s cree dans %s", index_id, catalog_id)

        for column in columns:
            if column in existing_columns:
                logger.info("Colonne %s deja presente dans %s",
                            column, catalog_id)
                continue
            capi.add_column(catalog, column)
            touched = True
            logger.info("Colonne %s creee dans %s", column, catalog_id)

        if touched:
            created[catalog_id] = new_indexes
    return created

def reindex_sample_search():
    """Reconstruit uniquement l'index textuel natif (C06).

    Les codes/valeurs historiques ne sont pas modifies. Ne pas declarer
    un nouvel index ni effacer le catalogue. En cas d'echec, laisser
    GenericSetup annuler la transaction plutot que valider le profil.
    """
    index = "listing_searchable_text"
    if not capi.reindex_index(SAMPLE_CATALOG, index):
        raise RuntimeError("Sample catalog search index unavailable")
    logger.info("C06: index textuel des echantillons reconstruit")


def reindex_report_search():
    """C15: reconstruire uniquement l'index textuel natif des rapports."""
    if not capi.reindex_index(REPORT_CATALOG, "arreport_searchable_text"):
        raise RuntimeError("Report catalog search index unavailable")
    logger.info("C15: index textuel des rapports reconstruit")


def reindex_catalog(catalog_id, indexes):
    """Reindexe tous les objets d'un catalogue pour les index donnes.

    On passe par catalog_object() plutot que par reindex_index() afin de
    mettre a jour l'index ET les colonnes de metadonnees en une seule
    passe.
    """
    catalog = capi.get_catalog(catalog_id)
    brains = catalog({})
    total = len(brains)
    logger.info("Reindexation de %s objets dans %s pour %r",
                total, catalog_id, indexes)

    for num, brain in enumerate(brains):
        obj = api.get_object(brain, default=None)
        if obj is None:
            continue
        catalog.catalog_object(obj, idxs=indexes, update_metadata=True)
        if num and num % SAVEPOINT_EVERY == 0:
            transaction.savepoint(optimistic=True)
            logger.info("  ... %s/%s", num, total)

    logger.info("Reindexation de %s terminee (%s objets)",
                catalog_id, total)


def set_lab_defaults():
    """Ne remplace que les valeurs d'usine des champs du laboratoire."""
    setup = api.get_setup()
    changed = {}
    for name, (value, factory) in LAB_SETUP_DEFAULTS.items():
        field = setup.getField(name)
        if field is None or field.get(setup) not in factory:
            continue
        vocabulary = field.Vocabulary(setup)
        if value not in vocabulary:
            logger.warning("Valeur %r absente du vocabulaire %s", value, name)
            continue
        field.set(setup, value)
        changed[name] = value
    return changed


def set_first_weekday():
    """Conserve le jour choisi si ce n'est pas la valeur d'usine."""
    value = api.get_registry_record(FIRST_WEEKDAY_RECORD, default=None)
    if value in FIRST_WEEKDAY_FACTORY:
        ploneapi.portal.set_registry_record(FIRST_WEEKDAY_RECORD, FIRST_WEEKDAY)


def set_site_logo():
    """Pose le logo embarque seulement si aucun logo n'est choisi."""
    from plone.formwidget.namedfile.converter import b64encode_file
    setup = api.get_senaite_setup()
    if setup.getSiteLogo():
        return
    with open(SITE_LOGO_FILE, "rb") as handle:
        data = handle.read()
    setup.setSiteLogo(b64encode_file(u"logo-trimeta-groupe-blanc.png", data))
    setup.setSiteLogoCSS(SITE_LOGO_CSS)


def ensure_archetypes_edit_actions(portal):
    """Le controleur AT doit pouvoir reafficher un formulaire invalide.

    Certaines FTI ont l'alias edit=base_edit sans l'action object/edit.
    Le controleur traverse cette action en cas d'erreur de validation et
    leve sinon 'No edit action found', avec annulation de l'enregistrement.
    L'action ajoutee est masquee: aucun changement des menus ou permissions.
    """
    added = []
    for fti in portal.portal_types.objectValues():
        aliases = getattr(fti, "getMethodAliases", lambda: {})()
        if aliases.get("edit") != "base_edit":
            continue
        if any(action.getId() == "edit" for action in fti.listActions()):
            continue
        fti.addAction("edit", "Edit", "string:${object_url}/base_edit", "",
                      ("Modify portal content",), "object", visible=0)
        added.append(fti.getId())
    logger.info("Actions de retour au formulaire ajoutees: %r", added)
    return added

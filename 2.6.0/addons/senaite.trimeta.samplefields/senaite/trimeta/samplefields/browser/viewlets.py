# -*- coding: utf-8 -*-
"""
Viewlets injectant les ressources statiques de l'add-on.

Deux viewlets distincts, parce que les deux pages n'ont ni les memes
besoins ni le meme rendu:

- ReceptionSeparatorViewlet, sur le formulaire d'ajout d'echantillon:
  separateurs Reception/Analyse, autocompletion des champs libres,
  clavier numerique, et erreurs inline.

- QualitySectionsViewlet, sur les formulaires de modification: intitules
  des 7 sous-sections de l'onglet Assurance Qualite. Ces champs sont
  masques a la creation, donc inutiles sur ar_add.
"""

import json
import logging

from bika.lims.interfaces import IAnalysisRequest
from plone.app.layout.viewlets import ViewletBase
from zope.i18n import translate

from senaite.trimeta.samplefields.qualitydata.extender import (
    get_section_map)
from senaite.trimeta.samplefields.suggestions import SUGGESTION_FIELDS

logger = logging.getLogger("senaite.trimeta.samplefields")

RESOURCE_BASE = "++resource++senaite.trimeta.samplefields.static"

SCRIPT_TAG = (
    '<script type="text/javascript" '
    'id="trimeta-samplefields-script" '
    'data-portal-url="{portal_url}" '
    'src="{portal_url}/{resources}/reception_separator.js?v=2"></script>'
)

QA_SCRIPT_TAG = (
    '<script type="text/javascript">'
    'window.TRIMETA_QA_SECTIONS = {sections};'
    '</script>'
    '<script type="text/javascript" '
    'id="trimeta-qa-sections-script" '
    'src="{portal_url}/{resources}/quality_sections.js?v=4"></script>'
)

# Pages de modification, selon le rendu (Archetypes ou vue SENAITE).
EDIT_URL_MARKERS = ("/base_edit", "/edit", "/atct_edit")


class TrimetaViewletBase(ViewletBase):
    """Outillage commun aux viewlets de l'add-on."""

    def get_request_url(self):
        return self.request.get("ACTUAL_URL", "") or \
            self.request.get("URL", "")

    def get_portal_url(self):
        return self.portal_state.portal_url()


class ReceptionSeparatorViewlet(TrimetaViewletBase):
    """Ressources du formulaire de creation d'echantillon.

    La detection par nom de vue (__parent__.__name__) s'est averee peu
    fiable sur cette page AJAX; on se base sur l'URL de la requete, qui
    contient toujours '/ar_add' pour ce formulaire, qu'on y arrive par
    un client, un batch ou le dossier racine des echantillons.
    """

    def render(self):
        if "/ar_add" not in self.get_request_url():
            return ""
        return SCRIPT_TAG.format(
            portal_url=self.get_portal_url(),
            resources=RESOURCE_BASE,
        )


SUGGESTIONS_SCRIPT_TAG = (
    '<script type="text/javascript">'
    'window.TRIMETA_SUGGEST_FIELDS = {fields};'
    '</script>'
    '<script type="text/javascript" '
    'id="trimeta-suggestions-script" '
    'data-portal-url="{portal_url}" '
    'src="{portal_url}/{resources}/field_suggestions.js?v={version}"></script>'
)

# A incrementer a chaque modification de field_suggestions.js: le
# navigateur garde sinon l'ancienne version en cache.
SUGGESTIONS_SCRIPT_VERSION = 5


class FieldSuggestionsViewlet(TrimetaViewletBase):
    """Suggestions des champs libres, partout ou ils se saisissent.

    Formulaire de creation, page de l'echantillon (en-tete modifiable) et
    base_edit. Les champs Assurance Qualite (lots de solvants...) ne se
    saisissent qu'apres la creation.
    """

    def is_sample_page(self):
        return IAnalysisRequest.providedBy(self.context)

    def render(self):
        if "/ar_add" not in self.get_request_url() and \
                not self.is_sample_page():
            return ""
        return SUGGESTIONS_SCRIPT_TAG.format(
            fields=json.dumps(list(SUGGESTION_FIELDS)),
            portal_url=self.get_portal_url(),
            resources=RESOURCE_BASE,
            version=SUGGESTIONS_SCRIPT_VERSION,
        )


class QualitySectionsViewlet(TrimetaViewletBase):
    """Intitules des sous-sections Assurance Qualite.

    Les sous-sections sont definies une seule fois cote Python; elles
    sont serialisees ici pour le JavaScript. Ajouter un champ a une
    sous-section suffit donc a le voir apparaitre du bon cote du bon
    intitule.
    """

    def is_edit_page(self):
        url = self.get_request_url()
        return any(marker in url for marker in EDIT_URL_MARKERS)

    def get_sections_json(self):
        sections = []
        for section_id, title, fieldnames in get_section_map():
            sections.append({
                "id": section_id,
                "title": translate(title, context=self.request),
                "fields": fieldnames,
            })
        return json.dumps(sections)

    def render(self):
        if not IAnalysisRequest.providedBy(self.context) or not self.is_edit_page():
            return ""
        return QA_SCRIPT_TAG.format(
            portal_url=self.get_portal_url(),
            resources=RESOURCE_BASE,
            sections=self.get_sections_json(),
        )


class NumericFieldsViewlet(TrimetaViewletBase):
    """Conserve les virgules et signes sur les champs decimaux natifs."""

    def render(self):
        return (
            '<script src="{portal}/{resources}/numeric_fields.js?v=1"></script>'
            '<script src="{portal}/{resources}/analyst_reference.js?v=5"></script>'
            '<script src="{portal}/{resources}/repetition_queue.js?v=1"></script>'
            '<script src="{portal}/{resources}/repetition_autosave.js?v=1"></script>'
        ).format(portal=self.get_portal_url(), resources=RESOURCE_BASE)


class ExportNamesViewlet(TrimetaViewletBase):
    """Noms des exports navigateur sur toutes les pages du laboratoire."""

    def render(self):
        try:
            from xml.sax.saxutils import quoteattr
            from senaite.trimeta.samplefields.export_names import context_names
            names = context_names(self.context, self.request)
            from AccessControl import getSecurityManager
            from plone.protect import createToken
            from .sample_excel import STAFF
            roles = set(getSecurityManager().getUser().getRolesInContext(self.context))
            token = ""
            if (roles.intersection(STAFF | {"StockManager"}) and not roles.intersection(
                    {"Client", "ClientGuest", "RegulatoryInspector"})):
                token = createToken()
            from .bulk_create import available
            kinds = available(self.context) if token else []
            from .excel_log import admin
            if token and admin():
                kinds.append('journal')
            return ('<script data-export-context={context} data-export-pdf={pdf} '
                    'src="{portal}/{resources}/export_names.js?v=2"></script>'
                    '<script data-bulk-token={token} data-base={base} data-kinds={kinds} data-target={target} '
                    'src="{portal}/{resources}/bulk_import.js?v=5"></script>'
                    '<script src="{portal}/{resources}/worksheet_csv_format.js?v=2"></script>').format(
                        kinds=quoteattr(" ".join(kinds)), target=quoteattr(self.context.absolute_url()),
                        token=quoteattr(token), base=quoteattr(self.get_portal_url()),
                        context=quoteattr(names["context"]), pdf=quoteattr(names["pdf"]),
                        portal=self.get_portal_url(), resources=RESOURCE_BASE)
        except Exception:
            logger.exception("Noms des exports navigateur indisponibles")
            return ""


class WorksheetAnalystColumnsViewlet(TrimetaViewletBase):
    """Ajoute la nouvelle colonne aux preferences natives deja memorisees."""

    def render(self):
        try:
            from bika.lims import api
            from xml.sax.saxutils import quoteattr
            listing = api.get_view("analyses_classic_view", context=self.context,
                                   request=self.request)
            key = quoteattr("columns-" + listing.listing_identifier)
            return ('<script data-storage-key={key} '
                    'src="{portal}/{resources}/analyst_columns.js?v=3"></script>'
                    '<script data-worksheet-id={worksheet} '
                    'src="{portal}/{resources}/worksheet_csv.js?v=1"></script>').format(
                        key=key, worksheet=quoteattr(api.get_id(self.context)),
                        portal=self.get_portal_url(), resources=RESOURCE_BASE)
        except Exception:
            logger.exception("Preferences de colonnes de la Work Sheet inaccessibles")
            return ""

# -*- coding: utf-8 -*-
"""
Vue du tableau de bord Trimeta.

    /senaite/trimeta-dashboard

Assemblage
----------
Cette vue ne rend QUE le listing. La barre de filtres est dessinee par
un viewlet (dashboard/viewlets.py), qui la place dans la zone de
contenu.

Cette separation n'est pas cosmetique. Une premiere version prefixait
le formulaire au rendu de `__call__`, avec deux consequences visibles a
l'ecran:

- `senaite.app.listing` REUTILISE la meme vue pour ses requetes AJAX;
  le HTML se retrouvait donc devant la reponse JSON, et le navigateur
  affichait "JSON.parse: unexpected character at line 1 column 1" --
  le tableau restait vide;
- `__call__` rend la page COMPLETE, chrome compris: le formulaire
  atterrissait au-dessus de la barre de navigation SENAITE.

La vue reste donc un `ListingView` ordinaire, avec sa pagination, son
tri, sa bascule de colonnes et son export.

Le chargement des lignes, la pagination et le tri passent par AJAX.
senaite.app.listing construit la vue, PUIS injecte ses donnees dans le
formulaire et appelle `update()`; son script ajoute les parametres de
la page a l'adresse, que Zope ignore pour un corps JSON. Les filtres
sont donc relus dans `update()`, depuis toutes ces sources (voir
filters.merged_form). Lus seulement dans `__init__`, ils etaient ignores
par le navigateur: le tableau restait non filtre.

Securite
--------
Le sample_catalog filtre deja par `allowedRolesAndUsers`: un contact
client qui ouvrirait cette page n'y verrait que ses propres
echantillons. La permission zope2.View est cependant accordee aux
visiteurs anonymes sur la racine du site; la page, et sa barre de
filtres, ne leur sont donc pas servies (renvoi vers la connexion).
"""

import json
import logging
from xml.sax.saxutils import escape, quoteattr

from AccessControl import Unauthorized
from bika.lims import api
from bika.lims.utils import check_permission
from senaite.core.permissions import ViewResults
from senaite.trimeta.samplefields.dashboard.operators import fill_missing_operators
from plone import api as ploneapi
from DateTime import DateTime
from senaite.app.listing import ListingView
from senaite.core.catalog import ANALYSIS_CATALOG
from senaite.core.catalog import SAMPLE_CATALOG
from senaite.core.catalog import SETUP_CATALOG
from senaite.core.i18n import translate as t
from zope.i18nmessageid import MessageFactory

from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.dashboard import columns as cols
from senaite.trimeta.samplefields.dashboard import filters as flt
from senaite.trimeta.samplefields.dashboard import sorting
from senaite.trimeta.samplefields.result_precision import format_measure, request_decimal_mark
from senaite.trimeta.samplefields.datetime_policy import format_lab_datetime
from senaite.trimeta.samplefields.patches.datetime_display_patch import request_language
from senaite.trimeta.samplefields.dashboard.results import fetch_results
from senaite.trimeta.samplefields.dashboard.results import pick_result
from senaite.trimeta.samplefields.dashboard.results import sample_ids_in_range

_ = MessageFactory("senaite.trimeta.samplefields")

logger = logging.getLogger("senaite.trimeta.samplefields")

# Valeur impossible, utilisee quand un filtre ne selectionne AUCUN
# echantillon. Une liste vide dans une requete ZCatalog est ambigue --
# selon l'index elle peut etre ignoree, et le tableau afficherait alors
# tout le catalogue au lieu de rien. Un identifiant qui n'existe pas
# leve l'ambiguite.
NO_MATCH = "__trimeta_aucun_resultat__"


class VanillinFilterUnavailable(Exception):
    pass


class DashboardView(ListingView):
    """Tableau de bord: 20 colonnes, filtrables et exportables."""

    def __init__(self, context, request):
        super(DashboardView, self).__init__(context, request)

        self.dmk = request_decimal_mark(request, api.get_setup().getResultsDecimalMark())
        self.catalog = SAMPLE_CATALOG
        self.contentFilter = {
            "isRootAncestor": True,      # pas les partitions
            # DateReceived est absent avant reception: ZCatalog omettrait
            # ces echantillons du tri. created existe des la sauvegarde.
            "sort_on": "created",
            "sort_order": "descending",
        }

        self.title = t(_(u"Dashboard"))
        self.description = ""
        self.form_id = "trimeta_dashboard"

        # Vue de consultation: ni cases a cocher, ni boutons de
        # transition. Les afficher laisserait croire qu'on peut agir
        # sur les echantillons depuis ici.
        self.context_actions = {}
        self.show_select_column = False
        self.show_select_all_checkbox = False
        self.show_workflow_action_buttons = False
        self.show_column_toggles = True
        self.show_search = True
        self.pagesize = 50

        self.columns = cols.build_columns()
        self.review_states = [{
            "id": "default",
            "title": t(_(u"All")),
            "contentFilter": {},
            "transitions": [],
            "custom_transitions": [],
            "columns": list(self.columns.keys()),
        }]

        # Mots-cles lus par colonne de resultat, resolus a la premiere
        # utilisation (le filtre Vanilline en a besoin des __init__).
        self._column_keywords = None

        self._base_content_filter = dict(self.contentFilter)
        self.filters = {}

        # Identifiants de la page en cours, remplis par folderitem() et
        # consommes par folderitems() pour la requete groupee.
        self._page_ids = []
        self._results = {}

    def __call__(self):
        # Unauthorized declenche le renvoi de Plone vers l'ecran de
        # connexion, puis le retour ici une fois connecte.
        if ploneapi.user.is_anonymous():
            raise Unauthorized("trimeta-dashboard")
        try:
            return super(DashboardView, self).__call__()
        except VanillinFilterUnavailable:
            message = u"Filtre Vanilline indisponible. Rechargez le tableau avant tout export."
            response = self.request.response
            response.setHeader("Cache-Control", "no-store")
            response.setStatus(503)
            if self.traverse_subpath:
                response.setHeader("Content-Type", "application/json")
                return json.dumps(self.json_message(message, status=503))
            response.setHeader("Content-Type", "text/plain; charset=utf-8")
            return message.encode("utf-8")

    # -- filtres --------------------------------------------------------

    def update(self):
        # avant l'update d'origine, pour ne pas ecraser ce qu'elle ajoute
        self.refresh_filters()
        super(DashboardView, self).update()

    def refresh_filters(self):
        """Relit les filtres et reconstruit la requete depuis sa base."""
        form = flt.merged_form(self.request.form,
                               self.request.get("QUERY_STRING", ""),
                               self.form_id)
        self.filters = flt.read_filters(form)
        self.additional_hidden_fields = flt.hidden_fields(self.filters)
        self.contentFilter = dict(self._base_content_filter)
        self.apply_filters()

    def to_date(self, value, end_of_day=False):
        """Convertit une date de formulaire, ou None si elle est illisible.

        Une date mal saisie doit desactiver ce critere, pas faire tomber
        la page.
        """
        text = to_text(value).strip()
        if not text:
            return None
        if end_of_day:
            text = "{} 23:59:59".format(text)
        try:
            return DateTime(text)
        except Exception:
            logger.debug("Date de filtre illisible: %r", value)
            return None

    def apply_filters(self):
        """Traduit les criteres du formulaire en requete catalogue."""
        try:
            self.contentFilter.update(
                flt.build_query(self.filters, to_date=self.to_date))
        except Exception:
            # Un filtre qui echoue doit rendre le tableau non filtre,
            # pas une page d'erreur.
            logger.exception("Application des filtres impossible")
        try:
            self.apply_result_range()
        except Exception:
            logger.exception("Filtre Vanilline indisponible")
            raise VanillinFilterUnavailable()

    def readable_analyses(self, query):
        brains = api.get_tool(ANALYSIS_CATALOG)(query)
        for brain in brains:
            analysis = api.get_object(brain)
            if (analysis is not None and check_permission("View", analysis)
                    and check_permission(ViewResults, analysis)):
                yield brain

    def apply_result_range(self):
        """Filtre de plage sur la vanilline.

        Il ne peut pas s'exprimer en requete catalogue -- `getResult`
        n'est qu'une colonne de metadonnees -- et il doit pourtant
        s'appliquer AVANT la pagination, sinon le nombre de pages
        annonce serait faux. D'ou cette resolution prealable en une
        liste d'identifiants, passee au sample_catalog via `getId`, qui
        lui est indexe.
        """
        minimum = self.filters.get("van_min")
        maximum = self.filters.get("van_max")
        if not minimum and not maximum:
            return

        keywords = (self.get_column_keywords().get(cols.VANILLIN_COLUMN)
                    or [cols.get_keyword_for(cols.VANILLIN_COLUMN)])
        matching = sample_ids_in_range(
            self.readable_analyses, keywords, minimum, maximum)

        if matching is None:
            return
        self.contentFilter["getId"] = matching or [NO_MATCH]

    # -- tri avant pagination ---------------------------------------------

    def is_valid_sort_index(self, sort_on):
        # Ces criteres sont geres par sort_brains(), jamais par un index
        # inexistant ni par un tri des seules lignes de la page courante.
        if sort_on in cols.MANUAL_SORTS:
            return False
        return super(DashboardView, self).is_valid_sort_index(sort_on)

    def sort_brains(self, brains, sort_on=None, instance_fallback=True):
        if sort_on not in cols.MANUAL_SORTS:
            return super(DashboardView, self).sort_brains(
                brains, sort_on=sort_on, instance_fallback=instance_fallback)
        brains = list(brains)
        try:
            descending = self.get_sort_order() == "descending"
            if sort_on == cols.SAMPLE_TYPE_SORT:
                return sorting.sort_sample_types(brains, descending)
            if sort_on == cols.VALIDATION_SORT:
                return sorting.sort_validation_dates(brains, descending)
            if sort_on == cols.DATE_RECEIVED_SORT:
                return sorting.sort_received_dates(brains, descending)
            keywords = self.get_column_keywords().get(cols.VANILLIN_COLUMN, [])
            sample_ids = [getattr(brain, "getId", "") for brain in brains]
            results = fetch_results(self.readable_analyses, sample_ids, keywords)
            return sorting.sort_vanillin(brains, results, keywords, descending)
        except Exception:
            logger.exception("Tri du tableau de bord impossible sur %s", sort_on)
            return brains

    # -- remplissage des lignes -------------------------------------------

    def folderitems(self):
        """Ajoute les resultats d'analyse, en une requete pour la page."""
        self._page_ids = []
        items = super(DashboardView, self).folderitems()

        try:
            column_keywords = self.get_column_keywords()
            keywords = sorted(set(
                k for kws in column_keywords.values() for k in kws))
            selected = {}
            self._results = fetch_results(
                self.readable_analyses, self._page_ids, keywords,
                selected=selected)

            for item in items:
                per_sample = self._results.get(item.get("_trimeta_id"), {})
                for column_id, kws in column_keywords.items():
                    item[column_id] = format_measure(pick_result(per_sample, kws),
                                                     self.dmk)
                fill_missing_operators(item, per_sample, column_keywords,
                                       selected, self.read_assigned_operator)

            self.warn_about_empty_columns(keywords)
        except Exception:
            # Des colonnes de resultats vides restent lisibles; une
            # page d'erreur, non.
            logger.exception("Resultats d'analyse non rapportes")

        return items

    def read_assigned_operator(self, brain):
        """Lecture ponctuelle des seules analyses dont l'operateur AQ manque."""
        try:
            analysis = api.get_object(brain)
            if (getattr(analysis, "portal_type", "") != "Analysis"
                    or not check_permission("View", analysis)
                    or not check_permission(ViewResults, analysis)):
                return u""
            field = analysis.getField("AssignedLabAnalyst")
            if field is None or not field.checkPermission("view", analysis):
                return u""
            contact = field.get(analysis)
            if (contact is not None
                    and getattr(contact, "portal_type", "") == "LabContact"):
                return to_text(api.get_title(contact))
        except Exception:
            logger.exception("Operateur affecte indisponible")
        return u""

    def folderitem(self, obj, item, index):
        """Colonnes issues du catalogue, lues sur le brain.

        Aucun `api.get_object` ici: c'est ce qui permet a un tableau de
        plusieurs centaines de lignes de rester utilisable.
        """
        item = super(DashboardView, self).folderitem(obj, item, index)
        try:
            sample_id = getattr(obj, "getId", "") or ""
            item["_trimeta_id"] = sample_id
            self._page_ids.append(sample_id)

            for key, attr in cols.get_metadata_map().items():
                value = (sorting.current_validation_date(obj)
                         if key == "DateVerified" else getattr(obj, attr, ""))
                item[key] = (format_measure(value, self.dmk)
                             if key == 'ReceptionWeight' else self.format_value(value))
        except Exception:
            logger.exception("Ligne %s incomplete", index)
        # Keep the plain value for search, sorting and export.
        # Only replace its visual representation in the listing.
        try:
            code = item.get("SampleCode")
            get_url = getattr(obj, "getURL", None)

            if code and callable(get_url):
                url = get_url()

                if url:
                    item.setdefault("replace", {})["SampleCode"] = (
                        u'<a href={}>{}</a>'.format(
                            quoteattr(to_text(url)),
                            escape(to_text(code)),
                        )
                    )
        except Exception:
            logger.exception("Lien echantillon indisponible")

        return item

    def format_value(self, value):
        """Texte affichable.

        Les dates passent par `to_str_date`, fourni par ListingView:
        c'est lui qui applique le format attendu par le listing, plutot
        qu'une conversion maison qui figerait la langue.
        """
        if not value:
            return ""
        if isinstance(value, DateTime):
            try:
                language = request_language(self.request)
                if language:
                    return format_lab_datetime(value, language)
                return self.to_str_date(value)
            except Exception:
                return to_text(value.strftime("%Y-%m-%d"))
        return to_text(value)

    def get_column_keywords(self):
        """{colonne de resultat: [mots-cles]}, resolus une fois par vue.

        Services actifs lus dans le setup_catalog (mot-cle et intitule,
        colonnes de metadonnees). En cas d'echec, les mots-cles configures
        sont gardes tels quels: voir cols.resolve_column_keywords.
        """
        if self._column_keywords is None:
            try:
                brains = api.search({"portal_type": "AnalysisService",
                                     "is_active": True}, SETUP_CATALOG)
                services = [(getattr(b, "getKeyword", ""),
                             getattr(b, "Title", "")) for b in brains]
            except Exception:
                logger.exception("Services d'analyse illisibles")
                services = []
            self._column_keywords = cols.resolve_column_keywords(services)
        return self._column_keywords

    def warn_about_empty_columns(self, keywords):
        """Journalise les mots-cles qui ne ramenent jamais rien.

        Une faute de frappe dans DASHBOARD_ANALYSES ne provoque aucune
        erreur -- juste une colonne vide, que personne ne saurait
        expliquer. Cette trace donne la reponse dans les logs.
        """
        if not self._page_ids or not self._results:
            return
        seen = set()
        for per_sample in self._results.values():
            seen.update(per_sample.keys())
        missing = [k for k in keywords if k not in seen]
        if missing:
            logger.info(
                "Tableau de bord: aucun resultat pour les mots-cles %s. "
                "Verifier la colonne Keyword dans Configuration > "
                "Analyses, et DASHBOARD_ANALYSES dans dashboard/"
                "columns.py.", ", ".join(missing))

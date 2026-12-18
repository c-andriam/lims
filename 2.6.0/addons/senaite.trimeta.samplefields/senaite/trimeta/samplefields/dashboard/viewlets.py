# -*- coding: utf-8 -*-
"""
Placement de la barre de filtres dans la page.

Pourquoi un viewlet
-------------------
Le formulaire doit apparaitre DANS la zone de contenu, au-dessus du
tableau, et surtout ne jamais toucher au rendu de la vue elle-meme:
`senaite.app.listing` reutilise la vue pour ses requetes AJAX, et tout
ce qu'on ajouterait a son rendu corromprait la reponse JSON.

Un viewlet resout les deux d'un coup: il est rendu par le gabarit de
page, donc au bon endroit et uniquement pour une vraie page HTML.

Detection de la page
--------------------
On se base sur l'URL de la requete, comme les viewlets de la section
Assurance Qualite. Le nom de la vue (`__parent__.__name__`) s'est
avere peu fiable sur les pages qui font des appels AJAX -- ce qui est
precisement le cas ici.
"""

import json
import logging

from plone.app.layout.viewlets import ViewletBase
from senaite.core.i18n import translate as t
from zope.i18nmessageid import MessageFactory

from senaite.trimeta.samplefields.dashboard import columns as cols
from senaite.trimeta.samplefields.dashboard.filterbar import FilterBar

_ = MessageFactory("senaite.trimeta.samplefields")

logger = logging.getLogger("senaite.trimeta.samplefields")

# Fragment d'URL identifiant la page du tableau de bord.
DASHBOARD_MARKER = "trimeta-dashboard"

RESOURCE_BASE = "++resource++senaite.trimeta.samplefields.static"

# Version du script, reportee en parametre d'URL.
#
# Sans elle, le navigateur continue de servir le fichier qu'il a en
# cache: un correctif deploye sur le serveur reste alors invisible, et
# on croit qu'il n'a pas fonctionne. L'incrementer a chaque
# modification de dashboard.js force le rechargement.
#
# Doit rester en accord avec la constante VERSION du script lui-meme,
# lisible dans la console via window.TRIMETA_DASHBOARD_VERSION.
SCRIPT_VERSION = 8

SCRIPT_TAG = (
    u'<script type="text/javascript">'
    u'window.TRIMETA_DASHBOARD = {config};'
    u'</script>'
    u'<script type="text/javascript" '
    u'id="trimeta-dashboard-script" '
    u'src="{portal_url}/{resources}/dashboard.js?v={version}"></script>'
)


class DashboardScriptViewlet(ViewletBase):
    """Entree de barre laterale et infobulles d'en-tete.

    Rendu sur TOUTES les pages, contrairement au viewlet de la barre de
    filtres: le raccourci vers le tableau de bord doit etre disponible
    partout, pas seulement une fois qu'on y est deja.

    Le script lui-meme decide de ce qu'il applique: l'entree de barre
    laterale toujours, les infobulles seulement s'il trouve un tableau.
    """

    def get_portal_url(self):
        return self.portal_state.portal_url()

    def get_dashboard_url(self):
        return "{}/trimeta-dashboard".format(self.get_portal_url())

    def get_help_map(self):
        """{intitule court affiche: intitule complet}.

        L'appariement cote JavaScript se fait sur le texte rendu. Les
        deux faces viennent donc du meme catalogue de traduction, lu au
        meme instant: elles ne peuvent pas diverger.
        """
        labels = cols.get_column_labels()
        help_texts = cols.get_column_help()
        mapping = {}
        for key, short in labels.items():
            full = help_texts.get(key)
            if not full:
                continue
            short_text = t(short, context=self.request)
            full_text = t(full, context=self.request)
            if short_text and full_text and short_text != full_text:
                mapping[short_text] = full_text
        return mapping

    def get_config_json(self):
        from ..browser.inventory import access
        from bika.lims import api
        return json.dumps({
            "inventory": self.get_portal_url() + "/@@trimeta-inventory"
                         if access(api.get_portal(), allow_summary=True) else "",
            "url": self.get_dashboard_url(),
            "label": t(_(u"Dashboard"), context=self.request),
            "help": self.get_help_map(),
        })

    def render(self):
        try:
            return SCRIPT_TAG.format(
                config=self.get_config_json(),
                portal_url=self.get_portal_url(),
                resources=RESOURCE_BASE,
                version=SCRIPT_VERSION,
            )
        except Exception:
            logger.exception("Script du tableau de bord non injecte")
            return ""


class DashboardFiltersViewlet(ViewletBase):
    """Barre de filtres, au-dessus du tableau."""

    def get_request_url(self):
        return self.request.get("ACTUAL_URL", "") or \
            self.request.get("URL", "")

    def is_dashboard(self):
        """Vrai sur la page du tableau de bord, et nulle part ailleurs.

        Le test exclut les sous-chemins AJAX (`.../ajax_folderitems`):
        ils ne rendent pas de page, mais mieux vaut ne pas dependre de
        cette hypothese.
        """
        url = self.get_request_url()
        if DASHBOARD_MARKER not in url:
            return False
        return url.rstrip("/").endswith(DASHBOARD_MARKER)

    def render(self):
        if not self.is_dashboard():
            return ""
        try:
            filters = FilterBar(self.context, self.request).render()
            try:
                return self.shortcuts() + filters
            except Exception:
                logger.exception("Raccourcis du tableau de bord indisponibles")
                return filters
        except Exception:
            # Une page sans barre de filtres reste utilisable; une page
            # qui ne s'affiche plus, non.
            logger.exception("Viewlet du tableau de bord non rendu")
            return ""

    def shortcuts(self):
        from xml.sax.saxutils import quoteattr
        from bika.lims import api
        from ..browser.inventory import access
        site = api.get_portal()
        stock_role = access(site, allow_summary=True)
        if not stock_role:
            return u""
        root = site.absolute_url()
        if stock_role == "summary":
            return (u'<a class="btn btn-sm btn-outline-primary mb-2" href={}>'
                    u'Disponibilités du stock</a>').format(quoteattr(root + "/@@trimeta-inventory"))
        label = u""
        if getattr(site, "_trimeta_qa_seed", False):
            label = u'<span class="badge badge-info mr-2">Recette · données fictives</span>'
        return (u'<nav class="mb-2" aria-label="Accès rapides du laboratoire">'
                u'{}<a class="btn btn-sm btn-outline-primary mr-2" href={}>'
                u'Stock et inventaire</a>'
                u'<a class="btn btn-sm btn-outline-secondary" href={}>'
                u'Échantillons · Exporter / Importer Excel</a></nav>').format(
                    label, quoteattr(root + "/@@trimeta-inventory"),
                    quoteattr(root + "/samples"))

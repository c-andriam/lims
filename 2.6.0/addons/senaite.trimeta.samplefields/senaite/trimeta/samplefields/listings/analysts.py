# -*- coding: utf-8 -*-
"""Analyste affecte par analyse dans les echantillons et Work Sheets."""
from xml.sax.saxutils import escape, quoteattr
from bika.lims import api
from senaite.app.listing.interfaces import IListingViewAdapter, ITransposedListingView
from zope.interface import implementer
from zope.i18nmessageid import MessageFactory
from senaite.core.i18n import translate as t
from senaite.trimeta.samplefields import analysts
from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.listings.base import BaseListingAdapter, insert_column_after, show_in_all_states

_ = MessageFactory("senaite.trimeta.samplefields")


@implementer(IListingViewAdapter)
class AssignedAnalystAdapter(BaseListingAdapter):
    portal_types = ("Analysis",)

    def applies(self):
        query = getattr(self.listing, "contentFilter", None) or {}
        if "getWorksheetUID" in query:
            return True
        return super(AssignedAnalystAdapter, self).applies()

    def add_columns(self):
        if ITransposedListingView.providedBy(self.listing):
            return
        insert_column_after(self.listing.columns, "Analyst", analysts.FIELD, {
            "title": _(u"Assigned laboratory analyst"), "sortable":False})
        show_in_all_states(self.listing, analysts.FIELD)

    def fill_item(self, obj, item, index):
        analysis = api.get_object(obj)
        field = analysis.getField(analysts.FIELD)
        if field is None:
            return
        contact = field.get(analysis)
        title = api.get_title(contact) if contact is not None else ""
        item[analysts.FIELD] = title
        rendered = escape(to_text(title))
        if analysts.can_assign(analysis):
            from plone.protect.authenticator import createToken

            url = analysis.absolute_url() + "/trimeta-assign-analyst"
            selected = to_text(field.getRaw(analysis) or "")

            import json
            from senaite.core.catalog import CONTACT_CATALOG
            from senaite.core.browser.widgets.referencewidget import (
                ReferenceWidget,
            )

            widget = ReferenceWidget(
                catalog=CONTACT_CATALOG,
                query={"portal_type": "LabContact", "is_active": True},
                api_url="trimeta-analyst-search",
                allow_user_value=False,
                multi_valued=False,
                limit=10,
                display_template="<div>${SafeTitle}</div>",
                columns=[
                    {
                        "name": "Title",
                        "label": u"Nom",
                        "width": "65%",
                        "align": "left",
                    },
                    {
                        "name": "Username",
                        "label": u"Identifiant",
                        "width": "35%",
                        "align": "left",
                    },
                ],
            )

            attrs = widget.get_input_widget_attributes(
                analysis, field, selected
            )

            identifier = "trimeta-analyst-" + api.get_uid(analysis)

            attrs["data-id"] = json.dumps(identifier)
            attrs["data-name"] = json.dumps(identifier)

            if contact is not None and selected:
                attrs["data-records"] = json.dumps({
                    selected: {
                        "uid": selected,
                        "Title": to_text(title),
                        "Username": to_text(contact.getUsername() or ""),
                        "SafeTitle": escape(to_text(title)),
                    }
                })

            attributes = u" ".join(
                u"{}={}".format(name, quoteattr(to_text(value)))
                for name, value in sorted(attrs.items())
            )

            rendered = (
                u'<div class="trimeta-inline-analyst" '
                u'data-url={} data-revision={} '
                u'data-csrf={} data-current={}>'
                u'<div id={} '
                u'class="senaite-uidreference-widget-input" {}></div>'
                u'<small class="trimeta-analyst-status" '
                u'role="status" aria-live="polite"></small>'
                u'</div>'
            ).format(
                quoteattr(to_text(url)),
                quoteattr(to_text(analysts.revision(analysis))),
                quoteattr(to_text(createToken())),
                quoteattr(selected),
                quoteattr(to_text(identifier)),
                attributes,
            )
        item.setdefault("replace", {})[analysts.FIELD] = rendered
        if ITransposedListingView.providedBy(self.listing) and rendered:
            # Chaque cellule transposee represente une analyse distincte.
            # Conserver ses resultats et son export natif, ajouter seulement
            # le contact et le lien d'affectation a la suite de la cellule.
            after = item.setdefault("after", {})
            after["Result"] = (after.get("Result", "") + '<br />' + rendered)

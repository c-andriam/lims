# -*- coding: utf-8 -*-
"""Formulaire protege d'affectation d'un analyste de laboratoire."""
import logging
import json
import transaction
from Acquisition import aq_base
from AccessControl import Unauthorized
from bika.lims import api
from plone.protect import CheckAuthenticator
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.event import notify
from zope.lifecycleevent import ObjectModifiedEvent

from senaite.trimeta.samplefields import analysts
from senaite.trimeta.samplefields.compat import string_types, to_text

logger = logging.getLogger("senaite.trimeta.samplefields")


class AssignAnalystView(BrowserView):
    index = ViewPageTemplateFile("templates/analyst.pt")

    def __call__(self):
        if not analysts.can_assign(self.context):
            raise Unauthorized("Affectation de l'analyste interdite")
        self.error, self.saved = u"", False
        field = self.context.getField(analysts.FIELD)
        self.selected = field.getRaw(self.context) or ""
        self.token = analysts.revision(self.context)
        self.contacts = [(api.get_uid(c), api.get_title(c)) for c in analysts.eligible_analysts()]
        current = field.get(self.context)
        if current is not None and self.selected not in [uid for uid, _title in self.contacts]:
            self.contacts.append((self.selected, to_text(api.get_title(current)) + u" (inactif)"))
        if self.request.get("REQUEST_METHOD") == "POST":
            CheckAuthenticator(self.request)
            previous = self.selected
            checkpoint = transaction.savepoint(optimistic=True)
            try:
                sample = self.context.getRequest()

                for obj in (self.context, sample):
                    base = aq_base(obj)
                    if base._p_jar is not None:
                        base._p_jar.readCurrent(base)

                if not analysts.can_assign(self.context):
                    raise ValueError("Affectation interdite.")
                if self.request.form.get("revision") != self.token:
                    raise ValueError("L'affectation a change. Rechargez la page.")
                value = self.request.form.get("lab_analyst", "")
                if not isinstance(value, string_types):
                    raise ValueError("Choisissez un seul contact du laboratoire.")
                available = set(
                    api.get_uid(contact)
                    for contact in analysts.eligible_analysts()
                )

                if value and value not in available:
                    raise ValueError(
                        "Ce contact ne possede pas le profil Analyste."
                    )

                from AccessControl import getSecurityManager
                from senaite.trimeta.samplefields.security.revision import (
                    capture_revision,
                    prepare_revision,
                )

                manager = getSecurityManager()

                for obj in (self.context, sample):
                    if not manager.checkPermission("View", obj):
                        raise Unauthorized("Scientific access denied")

                if not field.checkPermission("set", self.context):
                    raise Unauthorized("Analyst field editing denied")

                captured = capture_revision(sample)

                field.set(self.context, value)
                self.context.reindexObject()
                notify(ObjectModifiedEvent(self.context))
                self.selected = field.getRaw(self.context) or ""

                if self.selected != value:
                    raise ValueError("Affectation non confirmee.")

                prepared = prepare_revision(captured)

                if prepared[2] != captured[3]:
                    raise ValueError(
                        "Unexpected scientific change during assignment"
                    )

                self.token = analysts.revision(self.context)
                self.saved = True
            except ValueError as error:
                checkpoint.rollback()
                self.saved = False
                self.selected = previous
                self.error = str(error)
                self.token = self.request.form.get("revision", "")
            except Exception:
                checkpoint.rollback()
                self.saved = False
                self.selected = previous
                logger.exception("Affectation de l'analyste annulee")
                self.error = u"Enregistrement impossible. Aucune affectation n'a ete modifiee."
                self.token = self.request.form.get("revision", "")
        if (
            self.request.get("REQUEST_METHOD") == "POST"
            and self.request.form.get("trimeta_inline") == "1"
        ):
            response = self.request.response
            response.setHeader("Content-Type", "application/json; charset=utf-8")
            response.setHeader("Cache-Control", "no-store")

            if not self.saved:
                response.setStatus(409)

            return json.dumps({
                "saved": self.saved,
                "selected": self.selected,
                "revision": self.token,
                "error": self.error,
            })

        return self.index()

    def back_url(self):
        return self.context.getRequest().absolute_url()


from senaite.core.browser.widgets.referencewidget_search import (
    ReferenceWidgetSearch,
)


class AnalystReferenceSearch(ReferenceWidgetSearch):
    """Native reference search restricted to eligible analysts."""

    def __call__(self):
        if not analysts.can_assign(self.context):
            raise Unauthorized("Recherche des analystes interdite")

        self.request.response.setHeader(
            "Content-Type", "application/json; charset=utf-8"
        )
        self.request.response.setHeader("Cache-Control", "no-store")

        return super(AnalystReferenceSearch, self).__call__()

    def search_results(self):
        from senaite.core.catalog import CONTACT_CATALOG

        query = api.parse_json(
            self.request.form.get("__search__", ""),
            self.request.form.get("__search__", ""),
        )

        if not isinstance(query, string_types):
            return []

        words = to_text(query).lower().replace("*", " ").split()

        requested = self.request.form.get("UID", "")
        requested = api.parse_json(requested, requested)

        if isinstance(requested, string_types):
            requested = [requested] if requested else []

        if not isinstance(requested, (list, tuple)):
            return []

        if any(not isinstance(uid, string_types) for uid in requested):
            return []

        selected = set(requested)

        uids = []

        for contact in analysts.eligible_analysts():
            uid = api.get_uid(contact)

            if selected and uid not in selected:
                continue

            searchable = (
                to_text(api.get_title(contact)) + u" " +
                to_text(contact.getUsername())
            ).lower()

            if all(word in searchable for word in words):
                uids.append(uid)

        if not uids:
            return []

        brains = api.search({
            "portal_type": "LabContact",
            "is_active": True,
            "UID": uids,
        }, CONTACT_CATALOG)

        return sorted(
            brains,
            key=lambda brain: (
                to_text(brain.Title).lower(),
                to_text(api.get_uid(brain)),
            ),
        )

    def get_ref_data(self, brain):
        from xml.sax.saxutils import escape

        data = super(AnalystReferenceSearch, self).get_ref_data(brain)

        contact = api.get_object(brain)

        data["uid"] = api.get_uid(contact)
        data["Title"] = to_text(api.get_title(contact))
        data["Username"] = to_text(contact.getUsername())
        data["SafeTitle"] = escape(data["Title"])

        return data

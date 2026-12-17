# -*- coding: utf-8 -*-
"""Tableau de rappels calcule a la consultation, en lecture seule."""
from AccessControl import Unauthorized, getSecurityManager
from Acquisition import aq_base
from DateTime import DateTime
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from bika.lims import api
from senaite.core.catalog import SETUP_CATALOG
from zope.annotation.interfaces import IAnnotations
from senaite.trimeta.samplefields.browser.inventory import STORE, access
from senaite.trimeta.samplefields import inventory as inv
from senaite.trimeta.samplefields.reminders import (
    purchase_alert, certificate_status, planned_calibrations)
from senaite.trimeta.samplefields.compat import string_types

LABELS = {
    "empty": u"Rupture", "low": u"Seuil atteint ou franchi",
    "overdue": u"Expir\u00e9", "due": u"Aujourd'hui", "upcoming": u"Proche",
    "not_started": u"Pas encore valide", "missing": u"Aucune p\u00e9riode visible exploitable",
}


def calendar_date(value):
    return value.asdatetime().date() if value else None


class RemindersView(BrowserView):
    template = ViewPageTemplateFile("templates/reminders.pt")

    def authorize(self):
        if self.request.get("REQUEST_METHOD") != "GET" or not access(self.context):
            raise Unauthorized("Reminders unavailable")

    def collect(self, today, horizon):
        self.authorize()
        store = IAnnotations(self.context).get(STORE)
        stock = []
        for row in store["items"].values() if store is not None else ():
            state = purchase_alert(row)
            if state:
                quantity = row["balance"] + row["issued"] if row["kind"] == "equipment" else row["balance"]
                stock.append(dict(code=row["code"], name=row["name"], state=LABELS[state],
                                  quantity=inv.fmt(quantity), minimum=inv.fmt(row["minimum"]),
                                  unit=row["unit"], urgent=state == "empty"))
        stock.sort(key=lambda row: (not row["urgent"], row["code"]))
        manager = getSecurityManager()
        reminders = []
        for brain in api.search({"portal_type": "Instrument", "is_active": True},
                                catalog=SETUP_CATALOG):
            obj = api.get_object(brain)
            if not manager.checkPermission("View", obj):
                continue
            # Do not expose hidden child objects or use them to derive status.
            def visible(child):
                return (aq_base(api.get_parent(child)) is aq_base(obj)
                        and manager.checkPermission("View", child))
            periods = [(calendar_date(cert.getValidFrom()), calendar_date(cert.getValidTo()))
                       for cert in obj.getCertifications() if visible(cert)]
            state, date = certificate_status(periods, today, horizon)
            common = dict(title=obj.Title(), url=obj.absolute_url())
            if state != "future":
                reminders.append(dict(common, kind=u"Certificat", date=date,
                                      state=LABELS[state], urgent=state == "overdue"))
            starts = [calendar_date(cal.getDownFrom()) for cal in obj.getCalibrations()
                      if visible(cal)]
            for date in planned_calibrations(starts, today, horizon):
                reminders.append(dict(common, kind=u"\u00c9talonnage planifi\u00e9", date=date,
                                      state=LABELS["due" if date == today.isoformat() else "upcoming"],
                                      urgent=False))
        reminders.sort(key=lambda row: (not row["urgent"], not bool(row["date"]),
                                         row["date"], row["title"], row["kind"]))
        return stock, reminders

    def __call__(self):
        self.authorize()
        raw = self.request.form.get("horizon", "30")
        if not isinstance(raw, string_types) or raw not in ("0", "7", "15", "30", "60", "90"):
            self.request.response.setStatus(400)
            return "Invalid reminder horizon"
        self.horizon = int(raw)
        self.today = DateTime().asdatetime().date()
        self.stock, self.reminders = self.collect(self.today, self.horizon)
        self.inventory_url = self.context.absolute_url() + "/@@trimeta-inventory"
        self.request.response.setHeader("Cache-Control", "private, no-store")
        return self.template()

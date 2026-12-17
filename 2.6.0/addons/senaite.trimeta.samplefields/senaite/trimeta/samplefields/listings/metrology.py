# -*- coding: utf-8 -*-
"""Colonnes consultatives de metrologie dans la liste native."""
from bika.lims import api
from senaite.app.listing.interfaces import IListingViewAdapter
from zope.interface import implementer
from zope.i18nmessageid import MessageFactory
from senaite.trimeta.samplefields.listings.base import BaseListingAdapter, show_in_all_states
from senaite.trimeta.samplefields.metrology_fields import FIELDS, calibration_assessment

_ = MessageFactory("senaite.trimeta.samplefields")
STATUS = "TrimetaMetrologyAssessment"
LABELS = {
    "ok": _(u"OK - dans les limites"),
    "nok": _(u"NOK - hors limites"),
    "missing": _(u"Limites ou unit\u00e9 non renseign\u00e9es"),
    "pending": _(u"Mesure en attente"),
    "invalid": _(u"Donn\u00e9es invalides"),
}


@implementer(IListingViewAdapter)
class CalibrationListingAdapter(BaseListingAdapter):
    portal_types = ("InstrumentCalibration",)

    def add_columns(self):
        keys = []
        for name, label, numeric in FIELDS:
            self.listing.columns.setdefault(name, {"title": label, "sortable": False})
            keys.append(name)
        self.listing.columns.setdefault(STATUS, {
            "title": _(u"Comparaison m\u00e9trologique (indicative)"), "sortable": False})
        show_in_all_states(self.listing, *(keys + [STATUS]))

    def fill_item(self, obj, item, index):
        calibration = api.get_object(obj)
        if getattr(calibration, "portal_type", None) != "InstrumentCalibration":
            return
        from AccessControl import getSecurityManager
        if not getSecurityManager().checkPermission("View", calibration):
            return
        for name, label, numeric in FIELDS:
            field = calibration.getField(name)
            item[name] = field.get(calibration) or "" if field is not None else ""
        item[STATUS] = LABELS[calibration_assessment(calibration)]

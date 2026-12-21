# -*- coding: utf-8 -*-
"""Fiche de vie native: lecture des interventions, sans copie ni mutation."""
from __future__ import unicode_literals
from AccessControl import getSecurityManager, Unauthorized
from Acquisition import aq_base
from bika.lims import api
from Products.Five.browser import BrowserView
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from zope.annotation.interfaces import IAnnotations
from .. import inventory as inv
from ..compat import to_text
from .inventory import STORE, access, readable_instrument
from bika.lims.browser.bika_listing import BikaListingView
from bika.lims.utils import get_link
from senaite.core.catalog import SETUP_CATALOG
from zope.i18nmessageid import MessageFactory
from senaite.trimeta.samplefields.listings.instruments import maintenance_type_value

_ = MessageFactory("senaite.trimeta.samplefields")
TYPES = ("InstrumentMaintenanceTask", "InstrumentCalibration",
         "InstrumentCertification", "InstrumentValidation")
LABELS = {
    "InstrumentMaintenanceTask": _(u"Intervention"),
    "InstrumentCalibration": _(u"\u00c9talonnage"),
    "InstrumentCertification": _(u"Certification"),
    "InstrumentValidation": _(u"Validation"),
}
EXTERNAL = frozenset(("Anonymous", "Client", "ClientGuest"))


def allowed_intervention(instrument, obj):
    manager = getSecurityManager()
    return (getattr(obj, "portal_type", None) in TYPES
            and aq_base(api.get_parent(obj)) is aq_base(instrument)
            and not EXTERNAL.intersection(manager.getUser().getRolesInContext(obj))
            and manager.checkPermission("View", obj))


def intervention_label(obj):
    label = LABELS[obj.portal_type]
    if obj.portal_type == "InstrumentMaintenanceTask":
        label = {"Repair": _(u"Panne / réparation"),
                 "Preventive": _(u"Entretien préventif")}.get(
                     maintenance_type_value(obj.getType()), label)
    return label


def intervention_dates(obj):
    if obj.portal_type == "InstrumentCertification":
        return obj.getValidFrom(), obj.getValidTo()
    return obj.getDownFrom(), obj.getDownTo()


class EquipmentLifeView(BikaListingView):
    """Une ligne par intervention native, triee par date de creation."""

    def __init__(self, context, request):
        manager = getSecurityManager()
        roles = manager.getUser().getRolesInContext(context)
        if EXTERNAL.intersection(roles) or not manager.checkPermission("View", context):
            raise Unauthorized("Equipment history unavailable")
        super(EquipmentLifeView, self).__init__(context, request)
        self.catalog = SETUP_CATALOG
        self.contentFilter = {
            "portal_type": list(TYPES),
            "path": {"query": api.get_path(context), "depth": 1},
            "sort_on": "created", "sort_order": "descending",
        }
        from .journal_display import Display
        self.display = Display()
        self.form_id = "trimeta_equipment_life"
        self.title = _(u"Fiche de vie - interventions")
        self.context_actions = {}
        self.allow_edit = False
        self.show_select_column = False
        self.show_workflow_action_buttons = False
        self.pagesize = 30
        self.columns = {
            "Title": {"title": _(u"Intervention"), "index": "sortable_title"},
            "TrimetaLifeType": {"title": _(u"Type"), "sortable": False},
            "TrimetaLifeCreated": {"title": _(u"Enregistrement (UTC+3)"), "index": "created"},
            "TrimetaLifeStart": {"title": _(u"Date / d\u00e9but"), "sortable": False},
            "TrimetaLifeEnd": {"title": _(u"Fin / validit\u00e9"), "sortable": False},
        }
        self.review_states = [{
            "id": "all", "title": _(u"Tout"), "contentFilter": {},
            "columns": ["Title", "TrimetaLifeType", "TrimetaLifeCreated",
                        "TrimetaLifeStart", "TrimetaLifeEnd"],
        }]
        self.default_review_state = "all"

    def allowed_object(self, obj):
        return allowed_intervention(self.context, obj)

    def isItemAllowed(self, brain):
        if not super(EquipmentLifeView, self).isItemAllowed(brain):
            return False
        return bool(self.allowed_object(api.get_object(brain)))

    def folderitem(self, obj, item, index):
        obj = api.get_object(obj)
        if not self.allowed_object(obj):
            raise Unauthorized("Equipment intervention unavailable")
        label = intervention_label(obj)
        start, end = intervention_dates(obj)
        item["replace"]["Title"] = get_link(item.get("url"), value=item.get("Title"))
        item["TrimetaLifeType"] = label
        item["TrimetaLifeCreated"] = self.display.date(utc(obj.created()))
        item["TrimetaLifeStart"] = self.ulocalized_time(start, long_format=1) if start else ""
        item["TrimetaLifeEnd"] = self.ulocalized_time(end, long_format=1) if end else ""
        return item


def utc(value):
    return value.toZone("UTC").strftime("%Y-%m-%d %H:%M:%S") if value else ""


class EquipmentTimelineView(BrowserView):
    """Combined read-only projection; the two source histories stay distinct."""
    template = ViewPageTemplateFile(str("templates/equipment_timeline.pt"))
    page_size = 30

    def collect(self):
        site = api.get_portal()
        if self.request.get("REQUEST_METHOD") != "GET" or not access(site):
            raise Unauthorized("Equipment timeline unavailable")
        uid = api.get_uid(self.context)
        try:
            instrument = readable_instrument(uid)
        except inv.Refused:
            raise Unauthorized("Equipment timeline unavailable")
        if aq_base(instrument) is not aq_base(self.context):
            raise Unauthorized("Equipment timeline unavailable")
        rows = []
        for child in instrument.objectValues():
            if not allowed_intervention(instrument, child):
                continue
            start, end = intervention_dates(child)
            rows.append(dict(date=utc(child.created()), source="native",
                             key=api.get_uid(child), kind=intervention_label(child),
                             title=to_text(child.Title()), url=child.absolute_url(),
                             start=utc(start), end=utc(end), actor="", before="",
                             after="", condition_before="", condition_after=""))
        store = IAnnotations(site).get(STORE)
        if store is not None:
            for event in store["journal"].values():
                if not inv.instrument_event(event, uid):
                    continue
                old, new = event["before"] or {}, event["after"] or {}
                unit = new.get("unit", "")
                rows.append(dict(date=event["date"], source="stock",
                                 key="%012d" % event["number"], kind=event["action"],
                                 title=event["identifier"], url="", start="", end="",
                                 actor=event["actor"],
                                 before=(inv.fmt(old.get("balance")) + " " + unit).strip(),
                                 after=(inv.fmt(new.get("balance")) + " " + unit).strip(),
                                 condition_before=old.get("condition", ""),
                                 condition_after=new.get("condition", "")))
        return sorted(rows, key=lambda row: (row["date"], row["source"], row["key"]),
                      reverse=True)

    def __call__(self):
        from .journal_display import Display
        self.display = Display()
        rows = self.collect()
        self.request.response.setHeader("Cache-Control", "private, no-store")
        try:
            raw = inv.clean(self.request.form.get("page", "1"), limit=7)
            inv.require(raw.isdecimal())
            page = int(raw)
            inv.require(1 <= page <= 1000000)
        except inv.Refused:
            self.request.response.setStatus(400)
            return "Page invalide."
        self.url = self.context.absolute_url() + "/@@trimeta-equipment-timeline"
        self.page = page
        self.pages = max(1, (len(rows) + self.page_size - 1) // self.page_size)
        self.rows = rows[(page - 1)*self.page_size:page*self.page_size]
        return self.template()

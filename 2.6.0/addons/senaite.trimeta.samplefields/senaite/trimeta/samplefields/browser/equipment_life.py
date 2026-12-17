# -*- coding: utf-8 -*-
"""Fiche de vie native: lecture des interventions, sans copie ni mutation."""
from AccessControl import getSecurityManager, Unauthorized
from Acquisition import aq_base
from bika.lims import api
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
            "TrimetaLifeCreated": {"title": _(u"Enregistrement"), "index": "created"},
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
        manager = getSecurityManager()
        return (getattr(obj, "portal_type", None) in TYPES
                and aq_base(api.get_parent(obj)) is aq_base(self.context)
                and not EXTERNAL.intersection(manager.getUser().getRolesInContext(obj))
                and manager.checkPermission("View", obj))

    def isItemAllowed(self, brain):
        if not super(EquipmentLifeView, self).isItemAllowed(brain):
            return False
        return bool(self.allowed_object(api.get_object(brain)))

    def folderitem(self, obj, item, index):
        obj = api.get_object(obj)
        if not self.allowed_object(obj):
            raise Unauthorized("Equipment intervention unavailable")
        kind = obj.portal_type
        label = LABELS[kind]
        if kind == "InstrumentMaintenanceTask":
            label = {"Repair": _(u"Panne / r\u00e9paration"),
                     "Preventive": _(u"Entretien pr\u00e9ventif")}.get(
                         maintenance_type_value(obj.getType()), label)
        start, end = None, None
        if kind == "InstrumentCertification":
            start, end = obj.getValidFrom(), obj.getValidTo()
        else:
            start, end = obj.getDownFrom(), obj.getDownTo()
        item["replace"]["Title"] = get_link(item.get("url"), value=item.get("Title"))
        item["TrimetaLifeType"] = label
        item["TrimetaLifeCreated"] = self.ulocalized_time(obj.created(), long_format=1)
        item["TrimetaLifeStart"] = self.ulocalized_time(start, long_format=1) if start else ""
        item["TrimetaLifeEnd"] = self.ulocalized_time(end, long_format=1) if end else ""
        return item

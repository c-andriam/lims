# -*- coding: utf-8 -*-
"""Read-only summary of worksheet controls for authorized staff."""
from AccessControl import getSecurityManager
from Products.Five.browser.pagetemplatefile import ViewPageTemplateFile
from bika.lims import api
from plone.app.layout.viewlets.common import ViewletBase
from senaite.core.permissions import ViewResults

from senaite.trimeta.samplefields.dashboard.results import to_number
from senaite.trimeta.samplefields.security.native import EXCLUDED_ROLES
from .quality import evaluate

LABELS = {
    "ok": u"OK",
    "nok": u"NOK — hors limites / out of range",
    "missing": u"Seuil absent ou non numérique / missing or nonnumeric limit",
    "invalid": u"Seuils incohérents / inconsistent limits",
    "pending": u"En attente / pending",
    "indeterminate": u"Non comparable / not comparable",
    "expired": u"Référence non valide / invalid reference",
}


def visible_checks(worksheet, manager):
    def readable(obj):
        return (obj is not None and manager.checkPermission("View", obj)
                and not EXCLUDED_ROLES.intersection(
                    manager.getUser().getRolesInContext(obj)))

    if not readable(worksheet) or not manager.checkPermission(ViewResults, worksheet):
        return []
    rows = []
    for item in worksheet.getAnalyses():
        if item.portal_type not in ("DuplicateAnalysis", "ReferenceAnalysis"):
            continue
        if not readable(item) or not manager.checkPermission(ViewResults, item):
            continue
        if api.get_workflow_status_of(item) in ("retracted", "cancelled", "rejected"):
            continue
        duplicate = item.portal_type == "DuplicateAnalysis"
        source = item.getAnalysis() if duplicate else item.getSample()
        if not readable(source):
            continue
        if duplicate and (not manager.checkPermission(ViewResults, source)
                          or not readable(source.getRequest())):
            continue
        status = evaluate(item, source)
        note = LABELS[status]
        if duplicate and to_number(source.getDuplicateVariation()) == 0:
            note += u" · 0 % SENAITE (défaut possible / possible default)"
        rows.append(dict(kind=u"Duplicata / Duplicate" if duplicate else u"Référence / Reference",
                         slot=worksheet.get_slot_position_for(item),
                         keyword=item.getKeyword(), note=note, status=status))
    return rows


class WorksheetQuality(ViewletBase):
    index = ViewPageTemplateFile("templates/quality.pt")

    def render(self):
        self.rows = visible_checks(self.context, getSecurityManager())
        return self.index() if self.rows else ""

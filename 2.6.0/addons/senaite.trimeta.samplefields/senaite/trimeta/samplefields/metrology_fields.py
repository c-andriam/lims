# -*- coding: utf-8 -*-
"""Champs facultatifs sur les interventions natives d'etalonnage."""
from Products.Archetypes.public import StringWidget
from archetypes.schemaextender.interfaces import IOrderableSchemaExtender
from bika.lims.interfaces import IInstrument, IInstrumentCalibration
from bika.lims.browser.widgets import DateTimeWidget
from senaite.trimeta.samplefields.extender import ExtDateTimeField
from zope.component import adapts
from zope.interface import implementer
from zope.i18nmessageid import MessageFactory

from senaite.trimeta.samplefields.extender import ExtStringField, ADD_VISIBLE
from senaite.trimeta.samplefields.metrology import blank, assess
from senaite.trimeta.samplefields.dashboard.results import to_number

_ = MessageFactory("senaite.trimeta.samplefields")
SCHEMATA = "Metrologie"
FIELDS = (
    ("TrimetaTarget", _(u"Valeur cible"), True),
    ("TrimetaMeasured", _(u"Valeur mesur\u00e9e"), True),
    ("TrimetaMeasureUnit", _(u"Unit\u00e9 de mesure"), False),
    ("TrimetaLowerLimit", _(u"Borne inf\u00e9rieure"), True),
    ("TrimetaUpperLimit", _(u"Borne sup\u00e9rieure"), True),
)


class MetrologyNumberField(ExtStringField):
    """Conserver les decimales exactes sans arrondi ni conversion flottante."""

    def validate(self, value, instance, *args, **kwargs):
        if not blank(value) and to_number(value) is None:
            return _(u"Nombre d\u00e9cimal invalide.")
        return super(MetrologyNumberField, self).validate(
            value, instance, *args, **kwargs)


def make_field(name, label, numeric):
    field_type = MetrologyNumberField if numeric else ExtStringField
    return field_type(name, required=False, schemata=SCHEMATA,
                      widget=StringWidget(label=label, visible=ADD_VISIBLE))


@implementer(IOrderableSchemaExtender)
class CalibrationMetrologyExtender(object):
    adapts(IInstrumentCalibration)
    fields = [make_field(*spec) for spec in FIELDS]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields

    def getOrder(self, schematas):
        schematas[SCHEMATA] = [field.getName() for field in self.fields]
        return schematas


@implementer(IOrderableSchemaExtender)
class InstrumentVerificationExtender(object):
    """One explicit due date per instrument, independent of certificates."""
    adapts(IInstrument)
    fields = [ExtDateTimeField(
        "TrimetaNextVerification", required=False, mode="rw", schemata=SCHEMATA,
        widget=DateTimeWidget(label=_(u"Next metrological verification"),
                              show_time=False, visible=ADD_VISIBLE, render_own_label=True))]

    def __init__(self, context):
        self.context = context

    def getFields(self):
        return self.fields

    def getOrder(self, schematas):
        names = list(schematas.get(SCHEMATA, ()))
        for field in self.fields:
            if field.getName() not in names:
                names.append(field.getName())
        schematas[SCHEMATA] = names
        return schematas


def calibration_assessment(calibration):
    """Lecture sans ecriture des valeurs stockees, hors workflow natif."""
    values = []
    for name, label, numeric in FIELDS:
        field = calibration.getField(name)
        values.append(field.get(calibration) if field is not None else None)
    return assess(*values)

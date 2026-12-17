# -*- coding: utf-8 -*-
"""Empreinte des champs descriptifs du COA, distincte du graphe D16."""
from decimal import Decimal
from DateTime import DateTime
from AccessControl import Unauthorized
from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint
from senaite.trimeta.samplefields.security.resolver import protect_read
from senaite.trimeta.samplefields.security.snapshot import object_uid
from senaite.trimeta.samplefields.security.ledger import current_approval

FIELDS = ("SampleCode", "AnalysisSheetNumber", "DateReceived", "AnalysisStart",
          "AnalysisEnd", "ReceptionWeight", "ReceptionTemperature", "Designation",
          "ClientSampleID", "Texture", "Color", "Aroma", "QuantityUnderAnalysis",
          "CodeArticle", "Contract", "EntryVoucher")
SCHEMA = "trimeta-coa-metadata-v1"


def scalar(value):
    if isinstance(value, DateTime):
        return value.toZone("UTC").ISO8601()
    if isinstance(value, (Decimal, float)):
        return str(value)
    return value


def metadata_digest(sample):
    """Lecture protegee des champs et des references natives selectionnes."""
    protect_read(sample)
    fields = {}
    for name in FIELDS:
        field = sample.getField(name)
        if field is None:
            raise Unauthorized("Missing COA metadata field")
        fields[name] = scalar(field.get(sample))
    field = sample.getField("FinalValidator")
    if field is None:
        raise Unauthorized("Missing COA reference field")
    fields["FinalValidator"] = field.getRaw(sample)
    for name, obj in (("client", sample.getClient()),
                      ("sample_type", sample.getSampleType())):
        if obj is None:
            raise Unauthorized("Missing COA reference")
        protect_read(obj)
        fields[name] = (object_uid(obj), obj.Title())
    return scientific_fingerprint(dict(schema=SCHEMA, uid=object_uid(sample), fields=fields))


def require_approved_metadata(sample):
    approval = current_approval(sample)
    if not approval or approval.get("coa_metadata_schema") != SCHEMA:
        raise Unauthorized("COA metadata approval missing; migration required")
    value = metadata_digest(sample)
    if approval.get("coa_metadata_digest") != value:
        raise Unauthorized("Approved COA metadata changed")
    return value

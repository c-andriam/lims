# -*- coding: utf-8 -*-
"""Empreinte des champs descriptifs du COA, distincte du graphe D16."""
from decimal import Decimal
from DateTime import DateTime
from AccessControl import Unauthorized
from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint
from senaite.trimeta.samplefields.security.resolver import protect_read
from senaite.trimeta.samplefields.security.snapshot import object_uid
from senaite.trimeta.samplefields.security.ledger import current_approval
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses

FIELDS = ("SampleCode", "AnalysisSheetNumber", "DateReceived", "AnalysisStart",
          "AnalysisEnd", "ReceptionWeight", "ReceptionTemperature", "Designation",
          "ClientSampleID", "Texture", "Color", "Aroma", "QuantityUnderAnalysis",
          "CodeArticle", "Contract", "EntryVoucher")
SCHEMA = "trimeta-coa-metadata-v2"


def scalar(value):
    if isinstance(value, DateTime):
        return value.toZone("UTC").ISO8601()
    if isinstance(value, (Decimal, float)):
        return str(value)
    return value


def reference(obj):
    if obj is None:
        return None
    protect_read(obj)
    return (object_uid(obj), obj.Title())


def optional_reference(sample, name):
    field = sample.getField(name)
    if field is None:
        raise Unauthorized("Missing COA reference field")
    obj = field.get(sample)
    if obj is None and field.getRaw(sample):
        raise Unauthorized("Unresolved COA reference")
    return obj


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
    signatory = optional_reference(sample, "FinalValidator")
    fields["signatory"] = reference(signatory)
    if signatory is not None:
        fields["signatory_job"] = signatory.getField("JobTitle").get(signatory)
    client, sample_type = sample.getClient(), sample.getSampleType()
    if client is None or sample_type is None:
        raise Unauthorized("Missing COA reference")
    fields["client"] = reference(client)
    fields["client_name"] = client.getField("Name").get(client)
    fields["sample_type"] = reference(sample_type)
    fields["specification"] = reference(optional_reference(sample, "Specification"))
    # Bind displayed method titles, not only their UIDs in the scientific graph.
    methods = []
    for analysis in resolve_sample_analyses(sample):
        protect_read(analysis)
        methods.append((object_uid(analysis), reference(analysis.getMethod())))
    fields["methods"] = sorted(methods, key=lambda row: row[0])
    return scientific_fingerprint(dict(schema=SCHEMA, uid=object_uid(sample), fields=fields))


def require_approved_metadata(sample):
    approval = current_approval(sample)
    if not approval or approval.get("coa_metadata_schema") != SCHEMA:
        raise Unauthorized("COA metadata approval missing; migration required")
    value = metadata_digest(sample)
    if approval.get("coa_metadata_digest") != value:
        raise Unauthorized("Approved COA metadata changed")
    return value

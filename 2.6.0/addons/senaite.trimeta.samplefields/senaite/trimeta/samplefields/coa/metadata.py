# -*- coding: utf-8 -*-
"""Empreinte des champs descriptifs du COA, distincte du graphe D16."""
import hashlib
from decimal import Decimal
from OFS.Image import Pdata
from DateTime import DateTime
from AccessControl import Unauthorized
from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint
from senaite.trimeta.samplefields.security.resolver import protect_read
from senaite.trimeta.samplefields.security.snapshot import object_uid
from senaite.trimeta.samplefields.security.ledger import current_approval
from senaite.trimeta.samplefields.security.ledger import COA_METADATA_SCHEMA as SCHEMA
from senaite.trimeta.samplefields.security.scientific_scope import resolve_sample_analyses

FIELDS = ("SampleCode", "AnalysisSheetNumber", "DateReceived", "AnalysisStart",
          "AnalysisEnd", "ReceptionWeight", "ReceptionTemperature", "Designation",
          "ClientSampleID", "Texture", "Color", "Aroma", "QuantityUnderAnalysis",
          "CodeArticle", "Contract", "EntryVoucher", "ClientOrderNumber")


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


def signature_digest(contact):
    """Hash the actual stored image bytes; never fetch a URL or expose bytes."""
    field = contact.getField("Signature")
    if field is None:
        raise Unauthorized("Missing signature field")
    image = field.get(contact)
    if not image:
        return None
    if getattr(image, "_p_jar", None) is not None:
        protect_read(image)
    data = image.data
    digest = hashlib.sha256()
    size = 0
    limit = 8 * 1024 * 1024
    while isinstance(data, Pdata):
        if getattr(data, "_p_jar", None) is not None:
            protect_read(data)
        chunk = data.data
        if not isinstance(chunk, bytes) or not chunk:
            raise Unauthorized("Invalid signature data")
        size += len(chunk)
        if size > limit:
            raise Unauthorized("Signature too large")
        digest.update(chunk)
        data = data.next
    if data is not None:
        if not isinstance(data, bytes):
            raise Unauthorized("Invalid signature data")
        size += len(data)
        if size > limit:
            raise Unauthorized("Signature too large")
        digest.update(data)
    if not size:
        return None
    return (size, digest.hexdigest())


def contact_evidence(contact):
    if contact is None:
        return None
    identity = reference(contact)
    return dict(identity=identity,
                fullname=contact.getFullname(),
                salutation=contact.getField("Salutation").get(contact),
                job=contact.getField("JobTitle").get(contact),
                department=reference(optional_reference(contact, "DefaultDepartment")),
                signature=signature_digest(contact))


def metadata_digest(sample):
    """Lecture protegee des champs et des references natives selectionnes."""
    protect_read(sample)
    fields = {}
    for name in FIELDS:
        field = sample.getField(name)
        if field is None:
            raise Unauthorized("Missing COA metadata field")
        fields[name] = scalar(field.get(sample))
    # Keep the previous digest for historical samples with no client code.
    code_field = sample.getField("ClientAssignedSampleCode")
    if code_field is None:
        raise Unauthorized("Missing client sample code field")
    code = code_field.get(sample)
    if code:
        fields["ClientAssignedSampleCode"] = code
    field = sample.getField("FinalValidator")
    if field is None:
        raise Unauthorized("Missing COA reference field")
    fields["FinalValidator"] = field.getRaw(sample)
    signatory = optional_reference(sample, "FinalValidator")
    fields["signatory"] = contact_evidence(signatory)
    # The native Impress model renders managers of the sample departments.
    departments = []
    for department in sample.getDepartments():
        identity = reference(department)
        # Department is Dexterity in SENAITE 2.6; use its native BBB API.
        manager = department.getManager()
        if manager is None and department.getRawManager():
            raise Unauthorized("Unresolved department manager")
        departments.append((identity, contact_evidence(manager)))
    fields["department_managers"] = sorted(departments, key=lambda row: row[0][0])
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

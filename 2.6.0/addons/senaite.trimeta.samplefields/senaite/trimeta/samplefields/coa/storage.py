# -*- coding: utf-8 -*-
"""Store final Trimeta reports from server-side data and current approvals."""
import hashlib
import uuid

import transaction

from AccessControl import Unauthorized
from Acquisition import aq_base
from Products.Archetypes.event import ObjectInitializedEvent
from Products.CMFPlone.utils import _createObjectByType
from plone.protect import CheckAuthenticator
from zope.event import notify
from bika.lims import api
from senaite.impress.publishview import PublishView
from senaite.impress.storage import PdfReportStorageAdapter

from senaite.trimeta.samplefields.coa.pdf import get_pdf
from senaite.trimeta.samplefields.coa.metadata import require_approved_metadata
from senaite.trimeta.samplefields.security.events import enforce_transition
from senaite.trimeta.samplefields.security.ledger import read_ledger

TEMPLATES = ("senaite.trimeta.samplefields:COA-Trimeta.pt",
             "senaite.trimeta.samplefields:COA-Trimeta-EN.pt")


def require_publishable(sample):
    state = api.get_workflow_status_of(sample)
    if api.get_portal_type(sample) != "AnalysisRequest" or state not in (
            "verified", "published"):
        raise Unauthorized("Scientific approval required")
    transition = "republish" if state == "published" else "publish"
    enforce_transition(sample, transition)
    return read_ledger(sample)["snapshot"]


def require_reissue_scope(context, request, sample):
    """Restrict the special published-report creation to its native scope."""
    if request.get("REQUEST_METHOD") != "POST":
        raise Unauthorized("POST required for reissue")
    CheckAuthenticator(request)
    context_type = api.get_portal_type(context)
    scope = sample if context_type == "AnalysisRequest" else sample.getClient()
    if context_type not in ("AnalysisRequest", "Client") or aq_base(context) is not aq_base(scope):
        raise Unauthorized("Reissue outside sample or client scope")
    if api.get_workflow_status_of(sample) != "published":
        raise Unauthorized("Published sample required")
    return require_publishable(sample)


def _create_reissued_report(context, request, sample, uid, binary, html, metadata, snapshot):
    """Use the same native AT factory/init as api.create, without its rename.

    SENAITE 2.6 always renames ARReport through manage_renameObject,
    which is denied in a published sample. A final opaque ID avoids
    that step. No role change, permission mutation or unrestricted
    user is introduced. This is not a generic content creation API.
    """
    if require_reissue_scope(context, request, sample) != snapshot:
        raise Unauthorized("Approved revision changed")
    if uid != api.get_uid(sample):
        raise Unauthorized("Unexpected reissue scope")
    identifier = "arreport-reissue-" + uuid.uuid4().hex
    if identifier in sample.objectIds():
        raise Unauthorized("Report identifier collision")
    report = _createObjectByType("ARReport", sample, identifier)
    api.edit(report, check_permissions=False, title="", AnalysisRequest=uid,
             ContainedAnalysisRequests=[uid], Pdf=binary, Html=html, Metadata=metadata)
    report.unmarkCreationFlag()
    notify(ObjectInitializedEvent(report))
    if (api.get_portal_type(report) != "ARReport"
            or aq_base(api.get_parent(report)) is not aq_base(sample)
            or report.getId() != identifier
            or aq_base(report.getAnalysisRequest()) is not aq_base(sample)
            or tuple(report.getContainedAnalysisRequests()) != (sample,)
            or require_reissue_scope(context, request, sample) != snapshot):
        raise Unauthorized("Unexpected reissued report")
    return report


class FinalReportStorage(PdfReportStorageAdapter):

    def store(self, pdf, html, uids, metadata=None):
        template = (metadata or {}).get("template")
        if template not in TEMPLATES or not uids or len(set(uids)) != len(uids):
            raise Unauthorized("Unsupported final report")
        samples = [api.get_object_by_uid(uid) for uid in uids]
        snapshots = [require_publishable(sample) for sample in samples]
        metadata_digests = [require_approved_metadata(sample) for sample in samples]
        published = [api.get_workflow_status_of(sample) == "published" for sample in samples]
        for sample, reissue in zip(samples, published):
            if reissue:
                require_reissue_scope(self.context, self.request, sample)
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            view = PublishView(self.context, self.request)
            reports = []
            for uid, sample, snapshot, reissue, digest in zip(
                    uids, samples, snapshots, published, metadata_digests):
                wrappers = view.generate_reports_for(
                    [uid], template=template, report_options={"provisional": False})
                if len(wrappers) != 1 or wrappers[0].get_uids() != [uid]:
                    raise Unauthorized("Unexpected report scope")
                wrapper = wrappers[0]
                binary = wrapper.pdf
                if not binary:
                    raise Unauthorized("Empty final report")
                metadata = wrapper.get_metadata(contained_requests=[uid])
                if reissue:
                    report = _create_reissued_report(
                        self.context, self.request, sample, uid, binary,
                        wrapper.html, metadata, snapshot)
                else:
                    report = api.create(sample, "ARReport", AnalysisRequest=uid,
                                        ContainedAnalysisRequests=[uid], Pdf=binary,
                                        Html=wrapper.html, Metadata=metadata)
                if require_approved_metadata(sample) != digest:
                    raise Unauthorized("COA metadata changed during generation")
                report._trimeta_coa_metadata_digest = digest
                report._trimeta_final_evidence = (
                    snapshot, hashlib.sha256(binary).hexdigest())
                reports.append(report)
            return reports
        except Exception:
            try:
                checkpoint.rollback()
            except Exception:
                transaction.doom()
                raise
            raise


def require_current_attachment(report):
    sample = report.getAnalysisRequest()
    snapshot = require_publishable(sample)
    digest = require_approved_metadata(sample)
    if getattr(aq_base(report), "_trimeta_coa_metadata_digest", None) != digest:
        raise Unauthorized("Reissue the metadata-approved report before sending")
    proof = getattr(aq_base(report), "_trimeta_final_evidence", None)
    if (not proof or tuple(report.getContainedAnalysisRequests()) != (sample,)):
        raise Unauthorized("Reissue the approved report before sending")
    pdf = get_pdf(report)
    if pdf is None or proof != (snapshot, hashlib.sha256(pdf.data).hexdigest()):
        raise Unauthorized("Report content or scientific revision changed")
    return (api.get_uid(report), api.get_uid(sample.getClient()), proof)

# -*- coding: utf-8 -*-
"""Store final Trimeta reports from server-side data and current approvals."""
import hashlib

import transaction

from AccessControl import Unauthorized
from Acquisition import aq_base
from bika.lims import api
from senaite.impress.publishview import PublishView
from senaite.impress.storage import PdfReportStorageAdapter

from senaite.trimeta.samplefields.coa.pdf import get_pdf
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


class FinalReportStorage(PdfReportStorageAdapter):

    def store(self, pdf, html, uids, metadata=None):
        template = (metadata or {}).get("template")
        if template not in TEMPLATES or not uids or len(set(uids)) != len(uids):
            raise Unauthorized("Unsupported final report")
        samples = [api.get_object_by_uid(uid) for uid in uids]
        snapshots = [require_publishable(sample) for sample in samples]
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            view = PublishView(self.context, self.request)
            reports = []
            for uid, sample, snapshot in zip(uids, samples, snapshots):
                wrappers = view.generate_reports_for(
                    [uid], template=template, report_options={"provisional": False})
                if len(wrappers) != 1 or wrappers[0].get_uids() != [uid]:
                    raise Unauthorized("Unexpected report scope")
                wrapper = wrappers[0]
                binary = wrapper.pdf
                if not binary:
                    raise Unauthorized("Empty final report")
                report = api.create(sample, "ARReport", AnalysisRequest=uid,
                                    ContainedAnalysisRequests=[uid], Pdf=binary,
                                    Html=wrapper.html, Metadata=wrapper.get_metadata(
                                        contained_requests=[uid]))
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
    proof = getattr(aq_base(report), "_trimeta_final_evidence", None)
    if (not proof or tuple(report.getContainedAnalysisRequests()) != (sample,)):
        raise Unauthorized("Reissue the approved report before sending")
    pdf = get_pdf(report)
    if pdf is None or proof != (snapshot, hashlib.sha256(pdf.data).hexdigest()):
        raise Unauthorized("Report content or scientific revision changed")
    return (api.get_uid(report), api.get_uid(sample.getClient()), proof)

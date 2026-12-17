# -*- coding: utf-8 -*-
"""
Pieces jointes d'un envoi de COA, nommees par le Code echantillon.

Surcharge de `bika.lims.browser.publish.emailview.EmailView`,
enregistree sur notre couche pour les deux contextes ou l'amont la
declare: le Client et l'echantillon.

Les noms sont uniques parmi les COA selectionnes, y compris sans casse.
Le meme nom est expose dans l'ecran et dans la piece jointe MIME.
La lecture du PDF est partagee avec les telechargements. Le reste --
destinataires, corps du message, controle de taille, journal d'envoi --
reste celui de SENAITE.

C'est le point le plus visible des trois pour le laboratoire: c'est le
nom que le client final lit dans sa boite aux lettres.
"""

import logging

import transaction
from AccessControl import Unauthorized
from Products.Five.browser import BrowserView

from bika.lims.browser.publish.emailview import EmailView
from bika.lims import api

from senaite.trimeta.samplefields.coa import filename as fn
from senaite.trimeta.samplefields.coa.pdf import get_pdf

logger = logging.getLogger("senaite.trimeta.samplefields")


class TrimetaEmailView(EmailView):
    """Ecran d'envoi dont les pieces jointes portent le Code
    echantillon."""

    def publish_samples(self):
        """Commit the complete workflow batch before handing mail to SMTP."""
        from Acquisition import aq_base
        from plone.protect import CheckAuthenticator
        from senaite.trimeta.samplefields.coa.storage import require_current_attachment
        if self.request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized("POST required")
        CheckAuthenticator(self.request)
        if self.attachments:
            raise Unauthorized("Only approved report attachments can be sent")
        reports = self.reports
        if not reports:
            raise Unauthorized("Select at least one approved report")
        context_type = api.get_portal_type(self.context)
        if context_type not in ("AnalysisRequest", "Client"):
            raise Unauthorized("Unsupported publication context")
        selected = []
        for report in reports:
            if report is None or api.get_portal_type(report) != "ARReport":
                raise Unauthorized("Invalid report selection")
            sample = report.getAnalysisRequest()
            if (sample is None or
                    aq_base(api.get_parent(report)) is not aq_base(sample)):
                raise Unauthorized("Invalid report scope")
            scope = sample if context_type == "AnalysisRequest" else sample.getClient()
            if aq_base(scope) is not aq_base(self.context):
                raise Unauthorized("Report outside publication context")
            selected.append((report, require_current_attachment(report)))
        checkpoint = transaction.savepoint(optimistic=True)
        try:
            super(TrimetaEmailView, self).publish_samples()
            # Bind only the selected, validated PDFs to this successful operation.
            for report, evidence in selected:
                report._trimeta_published_evidence = evidence
        except Exception:
            try:
                checkpoint.rollback()
            except Exception:
                transaction.doom()
                raise
            raise
        transaction.commit()

    def publish(self, sample):
        workflow = api.get_tool("portal_workflow")
        state = workflow.getInfoFor(sample, "review_state")
        transition = {"verified": "publish", "published": "republish"}
        workflow.doActionFor(sample, transition.get(state, "prepublish"))

    def get_report_filename(self, report):
        filenames = getattr(self, "_trimeta_report_filenames", None)
        if filenames is None:
            filenames = {}
            taken = set()
            for selected in self.reports:
                name = fn.unique_name(fn.get_report_filename(selected), taken)
                filenames[api.get_uid(selected)] = name
            self._trimeta_report_filenames = filenames
        return filenames.get(api.get_uid(report), fn.get_report_filename(report))

    def get_pdf(self, report):
        return get_pdf(report)


class RejectUploadedReportEmail(BrowserView):
    """Uploaded PDF bytes carry no server-side scientific approval."""

    def __call__(self):
        raise Unauthorized("Send the approved stored report through the laboratory workflow.")

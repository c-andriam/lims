# -*- coding: utf-8 -*-
"""Explicit scientific approval without publishing or regenerating a COA."""
from AccessControl import Unauthorized
from plone.protect import CheckAuthenticator, createToken
from Products.Five.browser import BrowserView
from senaite.trimeta.samplefields.security.ledger import approve, read_ledger, current_approval, renew_coa_metadata
from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint
from senaite.trimeta.samplefields.coa.metadata import SCHEMA
from senaite.trimeta.samplefields.security.policy import authorize
from senaite.trimeta.samplefields.security.resolver import resolve_context
from senaite.trimeta.samplefields.coa.metadata import metadata_digest


def approval_form(sample):
    previous = current_approval(sample)
    review = previous is not None
    facts = resolve_context(sample, None, "final_approve", metadata_review=review)
    if not authorize(action="final_approve", **facts):
        return None
    metadata = metadata_digest(sample)
    if review and previous.get("coa_metadata_schema") == SCHEMA and previous.get("coa_metadata_digest") == metadata:
        return None
    uid, revision, fingerprint = read_ledger(sample)["snapshot"]
    return dict(uid=uid, revision=str(revision), fingerprint=fingerprint,
                review=review, previous_approval=scientific_fingerprint(previous) if review else "",
                coa_metadata=metadata,
                token=createToken(), url=sample.absolute_url() +
                "/@@trimeta-final-approval")


class FinalApprovalView(BrowserView):

    def __call__(self):
        request = self.request
        if request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized("POST required")
        CheckAuthenticator(request)
        review = request.form.get("decision") == "metadata_review"
        if request.form.get("decision") not in (None, "approve", "metadata_review"):
            raise Unauthorized("Unknown approval decision")
        facts = resolve_context(self.context, None, "final_approve", metadata_review=review)
        if not authorize(action="final_approve", **facts):
            raise Unauthorized("Final approval denied")
        snapshot = read_ledger(self.context)["snapshot"]
        submitted = tuple(request.form.get(key) for key in
                          ("uid", "revision", "fingerprint"))
        if submitted != (snapshot[0], str(snapshot[1]), snapshot[2]):
            raise Unauthorized("Reload the scientific revision")
        metadata = metadata_digest(self.context)
        if request.form.get("coa_metadata") != metadata:
            raise Unauthorized("Reload the COA metadata")
        if review:
            try:
                renew_coa_metadata(self.context, snapshot, request.form.get("previous_approval"),
                                   metadata, request.form.get("reason"), **facts)
            except ValueError:
                raise Unauthorized("Metadata review denied; reload and verify the reason")
        else:
            approve(self.context, snapshot, coa_metadata_digest=metadata, **facts)
        from .excel_log import record
        record("AnalysisRequest", snapshot[0],
               u"Réexamen du certificat" if review else u"Approbation finale",
               {}, {"revision": snapshot[1], "approval": u"Approuvée"},
               request.form.get("reason", "") if review else "", source=u"SENAITE")
        return request.response.redirect(self.context.absolute_url(), status=303)

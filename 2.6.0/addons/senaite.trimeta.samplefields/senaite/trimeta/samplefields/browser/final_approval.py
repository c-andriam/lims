# -*- coding: utf-8 -*-
"""Explicit scientific approval without publishing or regenerating a COA."""
from AccessControl import Unauthorized
from plone.protect import CheckAuthenticator, createToken
from Products.Five.browser import BrowserView
from senaite.trimeta.samplefields.security.ledger import approve, read_ledger
from senaite.trimeta.samplefields.security.policy import authorize
from senaite.trimeta.samplefields.security.resolver import resolve_context
from senaite.trimeta.samplefields.coa.metadata import metadata_digest


def approval_form(sample):
    facts = resolve_context(sample, None, "final_approve")
    if not authorize(action="final_approve", **facts):
        return None
    uid, revision, fingerprint = read_ledger(sample)["snapshot"]
    return dict(uid=uid, revision=str(revision), fingerprint=fingerprint,
                coa_metadata=metadata_digest(sample),
                token=createToken(), url=sample.absolute_url() +
                "/@@trimeta-final-approval")


class FinalApprovalView(BrowserView):

    def __call__(self):
        request = self.request
        if request.get("REQUEST_METHOD") != "POST":
            raise Unauthorized("POST required")
        CheckAuthenticator(request)
        facts = resolve_context(self.context, None, "final_approve")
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
        approve(self.context, snapshot, coa_metadata_digest=metadata, **facts)
        return request.response.redirect(self.context.absolute_url(), status=303)

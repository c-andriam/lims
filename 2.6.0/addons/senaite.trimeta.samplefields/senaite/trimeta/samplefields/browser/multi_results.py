# -*- coding: utf-8 -*-
"""Use the sample display rules before the native multi-results transposition."""
from senaite.core.browser.samples.multi_results_classic import MultiResultsClassicView
from bika.lims import api
from bika.lims.browser.analyses import AnalysesView
from senaite.core.browser.samples.multi_results_transposed import MultiResultsTransposedView

from .sample_results import SampleResultPrecisionMixin


class TrimetaMultiAnalyses(SampleResultPrecisionMixin, AnalysesView):
    """Keep native permission checks and raw Result values."""


class TrimetaMultiResults(MultiResultsTransposedView):
    # Adapted from SENAITE.CORE 2.6.0, Copyright 2018-2025 SENAITE authors,
    # GPL-2.0. The native method hardcodes AnalysesView for each sample.
    def get_sample_folderitems(self, sample):
        view = TrimetaMultiAnalyses(sample, self.request)
        view.contentFilter = dict(self.contentFilter)
        view.contentFilter["getAncestorsUIDs"] = [api.get_uid(sample)]
        items = view.folderitems()
        # Native listing adds interim columns while building the rows.
        for key, column in view.columns.items():
            self.columns.setdefault(key, column)
        return items


class TrimetaMultiResultsClassic(MultiResultsClassicView):
    """Do not mount an AJAX listing whose endpoint the user cannot open."""

    def label(self, text):
        from zope.i18n import translate
        return translate(text, domain="senaite.core", context=self.request)

    def permitted(self, sample, permission):
        from AccessControl import getSecurityManager
        return getSecurityManager().checkPermission(permission, sample)

    def get_samples(self):
        samples = super(TrimetaMultiResultsClassic, self).get_samples()
        return [sample for sample in samples if self.permitted(sample, "View")]

    def contents_table(self, sample, poc):
        from senaite.core.permissions import ManageAnalysisRequests, ViewResults
        from xml.sax.saxutils import escape, quoteattr
        from ..compat import to_text

        if not self.permitted(sample, "View"):
            return u""
        if self.permitted(sample, ManageAnalysisRequests):
            return super(TrimetaMultiResultsClassic, self).contents_table(sample, poc)

        message = escape(self.label(
            u"Your permissions do not allow this table in classic view."))
        uid = api.get_uid(sample)
        if self.permitted(sample, ViewResults) and api.is_uid(uid):
            url = u"{}/multi_results?uids={}".format(
                to_text(self.context.absolute_url()), to_text(uid))
            label = escape(self.label(u"Open this sample in transposed view"))
            message += u' <a class="alert-link" href={}>{}</a>'.format(quoteattr(url), label)
        return u'<div class="alert alert-info" role="status">{}</div>'.format(message)

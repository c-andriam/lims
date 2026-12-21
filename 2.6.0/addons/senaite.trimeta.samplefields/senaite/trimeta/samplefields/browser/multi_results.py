# -*- coding: utf-8 -*-
"""Use the sample display rules before the native multi-results transposition."""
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

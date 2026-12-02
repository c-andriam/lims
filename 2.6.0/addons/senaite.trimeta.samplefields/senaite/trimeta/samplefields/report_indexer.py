# -*- coding: utf-8 -*-
"""Indexeur specifique au catalogue des rapports; aucun patch du core."""
from bika.lims.interfaces import IARReport
from plone.indexer import indexer
from senaite.core.interfaces import IReportCatalog
from senaite.core.catalog.indexer.arreport import (
    arreport_searchable_text as native_indexer)
from senaite.trimeta.samplefields.report_search import (
    extend_report_search, reindex_primary_reports)


@indexer(IARReport, IReportCatalog)
def arreport_searchable_text(instance):
    # La factory native plone.indexer produit un IIndexer appelable.
    # Appel direct pour eviter une resolution du nouvel adaptateur (recursion).
    native = native_indexer(instance)()
    return extend_report_search(native, instance.getAnalysisRequest())


def on_sample_modified(sample, event):
    reindex_primary_reports(sample)

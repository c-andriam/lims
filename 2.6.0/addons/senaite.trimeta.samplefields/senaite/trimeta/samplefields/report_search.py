# -*- coding: utf-8 -*-
"""C15: termes metier du rapport, limites a son echantillon primaire."""
from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.indexers import get_field_value
from senaite.trimeta.samplefields.sample_search import search_terms


def extend_report_search(native_text, sample):
    """Preserve le texte natif et ajoute uniquement les deux champs affiches.

    Pas de requete de catalogue, de lecture du PDF ni de changement de donnees.
    """
    native_text = to_text(native_text)
    if sample is None:
        return native_text
    terms = search_terms((get_field_value(sample, "SampleCode"),
                          sample.getClientSampleID()))
    return u" ".join([term for term in [native_text] + terms if term])


def reindex_primary_reports(sample):
    """Les rapports historiques suivent le code/lot courant de leur primaire.

    Les rapports multi-echantillons rattaches a un autre primaire ne sont
    pas enrichis avec les champs de cet echantillon.
    """
    for report in sample.getReports():
        primary = report.getAnalysisRequest()
        if primary is not None and primary.UID() == sample.UID():
            report.reindexObject(idxs=["arreport_searchable_text"])

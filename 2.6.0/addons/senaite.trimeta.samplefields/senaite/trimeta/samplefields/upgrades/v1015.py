# -*- coding: utf-8 -*-
"""C15: rendre recherchables les rapports historiques."""
from senaite.trimeta.samplefields.setuphandlers import reindex_report_search


def upgrade(tool):
    reindex_report_search()
    return True

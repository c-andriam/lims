# -*- coding: utf-8 -*-
"""C06: indexer les codes et provenances historiques."""
from senaite.trimeta.samplefields.setuphandlers import reindex_sample_search


def upgrade(tool):
    reindex_sample_search()
    return True

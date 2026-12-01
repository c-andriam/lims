# -*- coding: utf-8 -*-
"""Active les deux gabarits COA sans modification des echantillons."""
from senaite.trimeta.samplefields.setuphandlers import register_coa_template


def upgrade(tool):
    register_coa_template()
    return True

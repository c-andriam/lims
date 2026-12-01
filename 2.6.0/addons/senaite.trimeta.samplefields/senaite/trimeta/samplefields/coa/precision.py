# -*- coding: utf-8 -*-
"""Compatibilite du formateur COA avec la regle commune du LIMS."""
from senaite.trimeta.samplefields.result_precision import format_measure


def format_coa_number(value, decimalmark="."):
    return format_measure(value, decimalmark)

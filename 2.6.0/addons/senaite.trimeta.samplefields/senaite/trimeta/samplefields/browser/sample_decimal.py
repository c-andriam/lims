# -*- coding: utf-8 -*-
"""C11: presentation des champs FixedPoint de la fiche, sans calcul."""
import re
from senaite.trimeta.samplefields.compat import string_types, to_text

SAMPLE_DECIMAL_FIELDS = (
    "ReceptionWeight", "QuantityReceived", "QuantityUnderAnalysis",
    "TechSampleWeight", "MemberDiscount", "PodLength",
)

DECIMAL = re.compile(r"^[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[.,][0-9]+)\Z")


def display_decimal(value):
    """Texte numerique uniquement; ne jamais arrondir ni masquer un chiffre."""
    text = to_text(value)
    if not DECIMAL.match(text):
        return None
    text = text.replace(".", ",")
    whole, sep, fraction = text.partition(",")
    return whole + u"," + fraction.ljust(2, u"0")


def normalize_sample_decimal(name, value):
    """Le serveur natif recoit le point; les autres valeurs restent intactes."""
    if name in SAMPLE_DECIMAL_FIELDS and isinstance(value, string_types):
        if DECIMAL.match(value):
            return value.replace(",", ".")
    return value

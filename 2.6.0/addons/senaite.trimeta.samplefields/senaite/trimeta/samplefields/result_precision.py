# -*- coding: utf-8 -*-
"""Regle commune de presentation des mesures Trimeta (pas de mutation)."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
from senaite.trimeta.samplefields.compat import to_text

NUMERIC_RESULT = re.compile(
    r"^([<>]=?)?\s*([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?)$")


def format_measure(value, decimalmark="."):
    """Deux decimales, arrondi au plus proche, demi-unites loin de zero.

    Une limite de detection est une borne et non une mesure: ne pas
    deplacer sa valeur scientifique par arrondi. Les textes et vides
    restent inchanges. Les exposants extremes ne sont pas developpes
    afin de borner la taille du rendu.
    """
    text = to_text(value)
    match = NUMERIC_RESULT.match(text.strip())
    if match is None:
        return text
    prefix, number = match.groups()
    try:
        original = Decimal(number.replace(",", "."))
        if abs(original.adjusted()) > 1000:
            return text
        with localcontext() as ctx:
            ctx.prec = max(28, len(original.as_tuple().digits) + 4,
                           original.adjusted() + 4)
            rounded = original.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if prefix and rounded != original:
            return text
        if not rounded:
            rounded = abs(rounded)
        result = (prefix or "") + format(rounded, "f")
    except (InvalidOperation, ValueError, OverflowError):
        return text
    return result.replace(".", ",") if decimalmark == "," else result

# -*- coding: utf-8 -*-
"""Presentation des chiffres du COA, sans modifier les resultats stockes."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

from senaite.trimeta.samplefields.worksheet.export import NUMERIC_RESULT
from senaite.trimeta.samplefields.compat import to_text


def format_coa_number(value, decimalmark="."):
    """Deux decimales pour les mesures ordinaires.

    Les limites de detection, la notation scientifique et les valeurs non
    nulles qui deviendraient zero restent exactes. Pas de conversion float.
    """
    value = to_text(value)
    match = NUMERIC_RESULT.match(value.strip())
    if match is None or match.group(1):
        return value
    number = match.group(2).replace(",", ".")
    if "e" in number.lower():
        return value
    try:
        with localcontext() as ctx:
            ctx.prec = max(28, len(number) + 4)
            original = Decimal(number)
            rounded = original.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if original and not rounded:
                return value
            if not rounded:
                rounded = abs(rounded)
            result = format(rounded, "f")
    except (InvalidOperation, ValueError):
        return value
    return result.replace(".", ",") if decimalmark == "," else result

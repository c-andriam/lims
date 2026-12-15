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
            # Localize the separator without rounding a detection limit.
            return text.replace(".", ",") if decimalmark == "," else text.replace(",", ".")
        if not rounded:
            rounded = abs(rounded)
        result = (prefix or "") + format(rounded, "f")
    except (InvalidOperation, ValueError, OverflowError):
        return text
    return result.replace(".", ",") if decimalmark == "," else result


def language_decimal_mark(language, fallback="."):
    """Le separateur de presentation suit la langue, pas la saisie."""
    code = to_text(language).lower().replace("_", "-").split("-")[0]
    return {"fr": ",", "en": "."}.get(code, fallback)


def request_decimal_mark(request, fallback="."):
    if request is None:
        return fallback
    try:
        from bika.lims import api
        language = api.get_tool("portal_languages").getPreferredLanguage()
        return language_decimal_mark(language, fallback)
    except Exception:
        return fallback


def format_interim_measure(interim, fallback, decimalmark="."):
    """Formate uniquement les repetitions/mesures numeriques sans choix.

    Conserve les codes de choix, textes, listes et valeurs brutes.
    """
    kind = interim.get("result_type") or ""
    keyword = to_text(interim.get("keyword"))
    if interim.get("choices") or kind not in ("", "numeric"):
        return fallback
    if kind != "numeric" and not re.match(r"^R[1-9][0-9]*$", keyword):
        return fallback
    raw = interim.get("value")
    if not NUMERIC_RESULT.match(to_text(raw).strip()):
        return fallback
    return format_measure(raw, decimalmark)


class MeasurePresentationMixin(object):
    """Point d'extension natif, appele apres le controle ViewResults."""

    def presentation_decimal_mark(self):
        return request_decimal_mark(getattr(self, "request", None), self.dmk)

    def get_formatted_interim(self, interim):
        native = super(MeasurePresentationMixin, self).get_formatted_interim(interim)
        return format_interim_measure(interim, native,
                                      self.presentation_decimal_mark())

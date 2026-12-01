# -*- coding: utf-8 -*-
"""C07: localisation native, limitee aux requetes de la couche Trimeta.

SENAITE importe aussi to_localized_time sous des alias historiques.
Les points d'entree verifies dans core 2.6.0 sont raccordes explicitement.
Aucune modification de DateTime, des widgets de saisie ni du stockage.
"""
import logging
import re

from bika.lims import api
from senaite.core.api import dtime
from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.datetime_policy import format_lab_datetime

logger = logging.getLogger("senaite.trimeta.samplefields")
ISO_DATE = re.compile(r"^\d{4}[-/]\d{2}[-/]\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2}| [A-Za-z0-9_+/-]+)?)?$")


def request_language(request):
    from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
    if request is None or not ISenaiteTrimetaLayer.providedBy(request):
        return None
    lang = api.get_tool("portal_languages").getPreferredLanguage()
    language = (lang or "").lower().replace("_", "-").split("-")[0]
    return language if language in ("fr", "en") else None


def make_localizer(original):
    def localized(dt, long_format=None, time_only=None, context=None,
                  request=None, default=""):
        if not dt:
            return default
        try:
            active_request = request if request is not None else api.get_request()
            language = request_language(active_request)
            if language:
                value = dt
                if isinstance(dt, string_types):
                    # Pas de relecture d'une chaine deja localisee.
                    if not ISO_DATE.match(dt.strip()):
                        raise ValueError("Ambiguous date string")
                    value = dtime.to_DT(dt)
                return format_lab_datetime(value, language, bool(long_format),
                                           bool(time_only))
        except Exception:
            logger.debug("C07: repli sur la localisation native", exc_info=True)
        return original(dt, long_format, time_only, context, request, default)
    localized._trimeta_c07 = True
    return localized


def apply_patch():
    from bika.lims import browser
    from senaite.core.browser.widgets import datetimewidget
    original = dtime.to_localized_time
    if getattr(original, "_trimeta_c07", False):
        return
    localized = make_localizer(original)
    dtime.to_localized_time = localized
    browser.ulocalized_time = localized
    datetimewidget.ut = localized
    logger.info("C07: localisation Trimeta FR/EN active")

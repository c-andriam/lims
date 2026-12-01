# -*- coding: utf-8 -*-
"""Terminologie COA, independante de la langue de l'interface."""
import re
from senaite.trimeta.samplefields.compat import to_text

TERMS = {
    u"Vanille noire": u"Black vanilla",
    u"Vanille rouge": u"Red vanilla",
    u"Vanille verte": u"Green vanilla",
    u"Vanille en poudre": u"Vanilla powder",
    u"Vanille poudre": u"Vanilla powder",
    u"Analyses chimiques - HPLC": u"Chemical analyses - HPLC",
    u"Analyses physico-chimiques": u"Physicochemical analyses",
    u"Analyses organoleptiques": u"Sensory analyses",
    u"Vanilline": u"Vanillin",
    u"Gluco-vanilline": u"Glucovanillin",
    u"Glucovanilline": u"Glucovanillin",
    u"Acide vanillique": u"Vanillic acid",
    u"PHB": u"PHB",
    u"Acide PHB": u"PHB acid",
    u"Taux d'humidité": u"Moisture content",
    u"Activité de l'eau": u"Water activity",
    u"Analyste HPLC": u"HPLC analyst",
    u"Analyste TH et AW": u"Moisture and water activity analyst",
    u"Analyste": u"Analyst",
    u"Souple": u"Pliable",
    u"Ferme": u"Firm",
    u"Poudre fine": u"Fine powder",
    u"Noir": u"Black",
    u"Rouge": u"Red",
    u"Vert": u"Green",
    u"Marron": u"Brown",
    u"Vanillé": u"Vanilla-like",
    u"Végétal": u"Vegetal",
    u"Bon": u"Good",
    u"Moyen": u"Moderate",
    u"Faible": u"Weak",
    u"Informations du laboratoire": u"Laboratory Information",
    u"En attente": u"Pending",
}
EN = {key.lower(): value for key, value in TERMS.items()}
FR = {value.lower(): key for key, value in TERMS.items()}
FR[u"vanilla powder"] = u"Vanille en poudre"
FR[u"glucovanillin"] = u"Gluco-vanilline"


def coa_term(value, language):
    """Traduit les valeurs connues; conserve les autres a l'identique."""
    text = to_text(value)
    if language == "en":
        return EN.get(text.strip().lower(), text)
    if language == "fr":
        return FR.get(text.strip().lower(), text)
    return text


def coa_decimal_mark(language, default="."):
    return {"fr": ",", "en": "."}.get(language, default)


_DAY_FIRST = re.compile(r"^(\d{2})/(\d{2})/(\d{4})(.*)$")


def coa_date(value, language):
    """English: ISO day order from the already localized timestamp."""
    text = to_text(value)
    if language == "en":
        match = _DAY_FIRST.match(text)
        if match:
            day, month, year, rest = match.groups()
            return u"{}-{}-{}{}".format(year, month, day, rest)
    return text

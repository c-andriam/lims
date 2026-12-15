# -*- coding: utf-8 -*-
"""
Recuperation des resultats d'analyse pour le tableau de bord.

Pourquoi une requete a part
---------------------------
Les sept colonnes de resultats du tableau de bord (Vanilline,
Gluco-vanilline, AC Vanillique, PHB, AC PHB, TH, AW) ne sont pas des
champs de l'echantillon: ce sont des objets `Analysis` rattaches a lui.
Elles ne peuvent donc pas venir du sample_catalog, et il n'y a rien a
ajouter de ce cote.

Elles sont lues dans l'analysis_catalog, en UNE requete pour toute la
page affichee, dans les metadonnees natives suivantes:

    getRequestID   identifiant de l'echantillon parent   index + colonne
    getKeyword     mot-cle du service                    index + colonne
    getResult      resultat saisi                        colonne
    getResultCaptureDate  date de saisie du resultat     index + colonne

Le profil 1011 ajoute getTrimetaDetectionLimitOperand pour conserver le
signe < ou >, stocke separement de getResult par le moteur natif.

Aucun objet n'est reveille depuis la ZODB: le cout est d'une requete
catalogue par affichage, quel que soit le nombre de lignes.

L'alternative aurait ete de denormaliser les resultats dans le
sample_catalog au moment de l'indexation. Plus rapide encore a
l'affichage, mais il aurait fallu reindexer l'echantillon a chaque
saisie de resultat -- un etat duplique a tenir coherent, donc une
source de valeurs fausses en silence.

Pourquoi le mot-cle et pas l'intitule
-------------------------------------
Un service peut etre renomme dans l'interface; son mot-cle (Keyword)
est la cle stable. Un mot-cle qui ne correspond a aucun service actif
est remplace par ceux des services reconnus a leur intitule (voir
columns.resolve_column_keywords); a defaut, la colonne reste vide,
jamais en erreur.

Le cas des resultats censures
-----------------------------
SENAITE enregistre les limites de detection sous la forme "<0.5" ou
">100". Ces valeurs ne sont pas des nombres et ne sont donc PAS
comparables: `to_number` renvoie None, et le filtre de plage les
ecarte. C'est volontaire. Traiter "<0.5" comme 0.5 le ferait entrer
dans un intervalle auquel il n'appartient peut-etre pas, et personne
ne le verrait.
"""

import logging
import math
import re
import sys
from decimal import Decimal, InvalidOperation

from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.compat import to_text

logger = logging.getLogger("senaite.trimeta.samplefields")


_NUMBER = re.compile(r"^[+-]?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?$")
_MAX_RESULT = Decimal.from_float(sys.float_info.max)


def to_number(value):
    """Convertit un resultat en nombre comparable, ou None.

    Accepte la virgule decimale, saisie courante sur un poste
    francophone. Renvoie None pour tout ce qui n'est pas un nombre
    simple: chaine vide, texte, et limites de detection ("<0.5").
    """
    if value is None:
        return None
    text = to_text(value).strip().replace(",", ".")
    if not _NUMBER.match(text):
        return None
    try:
        # Keep the old upper limit without rounding the measured value.
        number = Decimal(text)
        if number.is_finite() and number.copy_abs() <= _MAX_RESULT:
            return number
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        pass
    return None


def _bounds(minimum, maximum):
    """An empty pair disables filtering. None indicates invalid input."""
    low, high = to_number(minimum), to_number(maximum)
    if ((low is None and to_text(minimum).strip()) or
            (high is None and to_text(maximum).strip())):
        return None
    return low, high


def in_range(value, minimum=None, maximum=None):
    """Le resultat tombe-t-il dans l'intervalle [minimum, maximum] ?

    Les deux bornes sont facultatives et independantes: renseigner la
    seule borne basse donne "au moins X". Une valeur non comparable
    (vide, texte, limite de detection) est hors intervalle des qu'une
    borne est posee.
    """
    bounds = _bounds(minimum, maximum)
    return bounds is not None and _matches(value, *bounds)


def _matches(value, low, high):
    number = to_number(value)
    if number is None:
        return False
    if low is not None and number < low:
        return False
    if high is not None and number > high:
        return False
    return True


CONFLICT = u"Reprises \u00e0 v\u00e9rifier"


def capture_rank(date):
    """Classe les dates Zope et horodatages numeriques dans le meme ordre."""
    if hasattr(date, "timeTime"):
        date = date.timeTime()
    if isinstance(date, string_types):
        return (False, 0)
    try:
        stamp = float(date)
    except (TypeError, ValueError, OverflowError):
        return (False, 0)
    if math.isnan(stamp) or math.isinf(stamp):
        return (False, 0)
    return (True, stamp)


def group_by_sample(brains, keywords=None, selected=None):
    """Range des brains d'analyses en {identifiant echantillon: {mot-cle: resultat}}.

    :param brains: brains de l'analysis_catalog
    :param keywords: mots-cles a retenir; None les prend tous
    """
    wanted = set(keywords) if keywords else None
    best = {}

    for brain in brains:
        sample_id = to_text(getattr(brain, "getRequestID", "")).strip()
        keyword = to_text(getattr(brain, "getKeyword", "")).strip()
        if not sample_id or not keyword:
            continue
        if wanted is not None and keyword not in wanted:
            continue

        result = to_text(getattr(brain, "getResult", "")).strip()
        operand = getattr(brain, "getTrimetaDetectionLimitOperand", "")
        if result and operand in ("<", ">") and not result.startswith(("<", ">")):
            result = operand + result
        rank = (bool(result), capture_rank(getattr(brain, "getResultCaptureDate", None)))
        key = (sample_id, keyword)
        current = best.get(key)
        if current is None or rank > current[0]:
            best[key] = (rank, result)
            if selected is not None:
                selected[key] = [brain]
        elif rank == current[0]:
            if result != current[1]:
                best[key] = (rank, CONFLICT)
            if selected is not None:
                selected.setdefault(key, []).append(brain)

    grouped = {}
    for (sample_id, keyword), (_rank, result) in best.items():
        grouped.setdefault(sample_id, {})[keyword] = result
    return grouped


def pick_result(per_sample, keywords):
    """Premier resultat renseigne parmi les mots-cles d'une colonne.

    :param per_sample: {mot-cle: resultat} d'un echantillon
    :param keywords: mots-cles de la colonne, par ordre de preference
    """
    per_sample = per_sample or {}
    for keyword in keywords or ():
        value = per_sample.get(keyword)
        if value:
            return value
    return ""


def fetch_results(catalog, sample_ids, keywords, selected=None):
    """Resultats des `keywords` pour les `sample_ids`, en une requete.

    :param catalog: l'analysis_catalog
    :param sample_ids: identifiants des echantillons de la page affichee
    :param keywords: mots-cles des services a ramener
    :returns: {identifiant echantillon: {mot-cle: resultat}}

    Renvoie un dictionnaire vide plutot que de lever: une colonne de
    resultats absente est un desagrement, un tableau de bord qui ne
    s'affiche plus est un arret de travail.
    """
    sample_ids = [s for s in (sample_ids or []) if s]
    keywords = [k for k in (keywords or []) if k]
    if not sample_ids or not keywords:
        return {}

    try:
        brains = catalog({
            "getRequestID": sample_ids,
            "getKeyword": keywords,
        })
        return group_by_sample(brains, keywords, selected=selected)
    except Exception:
        logger.exception(
            "Lecture des resultats impossible pour %s echantillon(s)",
            len(sample_ids))
        return {}


def sample_ids_in_range(catalog, keyword, minimum=None, maximum=None):
    """Identifiants dont le resultat affiche est dans l'intervalle.

    Sert au filtre de plage du tableau de bord. Il doit s'appliquer
    AVANT la pagination -- sinon le nombre de pages annonce serait faux
    -- d'ou cette requete prealable sur l'analysis_catalog, dont on
    ressort une liste d'identifiants passee ensuite au sample_catalog.

    La requete ne porte que sur le mot-cle, qui est indexe; le tri
    numerique se fait en Python, `getResult` n'etant qu'une colonne de
    metadonnees. `keyword` accepte un mot-cle ou une liste ordonnee,
    comme la colonne du tableau. Les reprises et le choix du service
    suivent exactement group_by_sample() puis pick_result(), utilises
    aussi par l'affichage. Une ancienne valeur dans l'intervalle ne
    doit pas retenir une ligne dont la valeur affichee est hors plage.

    :returns: liste d'identifiants, ou None si aucune borne n'est posee
        (aucun filtrage a appliquer -- a distinguer d'une liste vide,
        qui signifie "aucun echantillon ne correspond").
    """
    bounds = _bounds(minimum, maximum)
    if bounds is None:
        return []
    if bounds == (None, None):
        return None

    keywords = [keyword] if isinstance(keyword, string_types) \
        else list(keyword or [])
    if not keywords:
        return []

    brains = catalog({"getKeyword": keyword})
    grouped = group_by_sample(brains, keywords)
    return sorted(
        sample_id for sample_id, per_sample in grouped.items()
        if _matches(pick_result(per_sample, keywords), *bounds))

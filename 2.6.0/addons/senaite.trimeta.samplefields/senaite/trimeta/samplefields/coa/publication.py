# -*- coding: utf-8 -*-
"""Lecture seule de la publication de l'echantillon (pas du fichier PDF)."""
from senaite.trimeta.samplefields.compat import to_text

PUBLICATION_ACTIONS = ("publish", "republish")
CYCLE_BOUNDARIES = ("verify", "retract", "invalidate", "reject")


def public_person_name(*candidates):
    """Ne pas afficher un identifiant qui est une adresse de messagerie."""
    for candidate in candidates:
        name = to_text(candidate or u"").strip()
        if name and u"@" not in name:
            return name
    return u""


def publication_details(state, newest_first_history, display_name):
    """Derniere publication effective du cycle courant.

    SENAITE archive le PDF avant la transition de publication. Le
    workflow de l'echantillon ne prouve pas la remise d'un PDF particulier.
    Ne jamais confondre prepublish, generation ou telechargement avec
    publish/republish. Ne jamais recuperer un evenement d'un cycle ancien.
    """
    status = "published" if state == "published" else (
        "unpublished" if state else "unknown")
    result = {"status": status, "date": None, "actor": u"",
              "fullname": u"", "action": u""}
    if status != "published":
        return result
    for event in newest_first_history or ():
        action = event.get("action")
        if action in CYCLE_BOUNDARIES:
            break
        if action not in PUBLICATION_ACTIONS:
            continue
        # Une transition publiee doit etre coherente avec son etat cible.
        if event.get("review_state") not in (None, "", "published"):
            break
        actor = to_text(event.get("actor") or u"")
        result.update(date=event.get("time"), actor=actor, action=action)
        if actor:
            result["fullname"] = public_person_name(display_name(actor), actor)
        # Meme si cet evenement est incomplet, ne pas melanger ses
        # donnees avec celles d'une publication anterieure.
        break
    return result


MAX_GENERATION = 5


class GenerationLimit(ValueError):
    """Supervisor review required before any further issue."""


def next_generation(sample, language, transmitted=None):
    if language not in ("fr", "en"):
        raise ValueError("Invalid report language")
    counters = getattr(sample, "_trimeta_generations", {})
    if not isinstance(counters, dict) or any(
            key not in ("fr", "en") or type(number) is not int or number < 1
            for key, number in counters.items()):
        raise ValueError("Invalid generation sequence")
    declared = to_text(transmitted).strip()
    if declared and declared not in ("1", "2", "3", "4", "5"):
        raise ValueError("Invalid transmitted version")
    current = max(counters.get(language, 0), int(declared or "0"))
    # V5 is a stop for the sample, including a switch of report language.
    if current >= MAX_GENERATION or any(n >= MAX_GENERATION for n in counters.values()):
        raise GenerationLimit("V5 atteinte. Decision du responsable requise.")
    return current + 1


def record_generation(sample, report, language, transmitted=None):
    """Call with acquisition stripped, inside the storage savepoint only.

    Replace the mapping so ZODB detects concurrent writes. Do not derive
    an edition by counting surviving files or editing archived reports.
    """
    if hasattr(report, "_trimeta_generation"):
        raise ValueError("Already numbered report")
    number = next_generation(sample, language, transmitted)
    updated = dict(getattr(sample, "_trimeta_generations", {}))
    updated[language] = number
    sample._trimeta_generations = updated
    report._trimeta_generation = (language, number)


def generation_label(report):
    """Only show this report's own generation, never the latest counter."""
    marker = getattr(report, "_trimeta_generation", None)
    if (type(marker) is tuple and len(marker) == 2 and marker[0] in ("fr", "en")
            and type(marker[1]) is int and marker[1] > 0):
        return u"%s-%d" % (marker[0].upper(), marker[1])
    return u""

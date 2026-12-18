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


def record_generation(sample, report, language):
    """Call with acquisition stripped, inside the storage savepoint only.

    Each sample owns two high-water marks. Replace the entire dictionary
    so ZODB detects writes and concurrent generation conflicts. Never
    derive a number by counting surviving files or editing old reports.
    """
    if language not in ("fr", "en") or hasattr(report, "_trimeta_generation"):
        raise ValueError("Invalid or already numbered report")
    counters = getattr(sample, "_trimeta_generations", {})
    if not isinstance(counters, dict) or any(
            key not in ("fr", "en") or type(number) is not int or number < 1
            for key, number in counters.items()):
        raise ValueError("Invalid generation sequence")
    number = counters.get(language, 0) + 1
    updated = dict(counters)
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

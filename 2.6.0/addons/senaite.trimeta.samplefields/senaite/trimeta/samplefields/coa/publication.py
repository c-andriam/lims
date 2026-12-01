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

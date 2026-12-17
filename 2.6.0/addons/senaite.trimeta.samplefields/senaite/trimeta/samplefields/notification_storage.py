# -*- coding: utf-8 -*-
"""Stockage ZODB de la file simulee. Aucun point d'entree HTTP ni SMTP."""
from BTrees.OOBTree import OOBTree
from persistent.mapping import PersistentMapping

STORE = "senaite.trimeta.notifications.simulation.v1"


def fresh():
    return PersistentMapping(dict(mode="simulation", revision=0,
                                  items=OOBTree(), journal=OOBTree()))

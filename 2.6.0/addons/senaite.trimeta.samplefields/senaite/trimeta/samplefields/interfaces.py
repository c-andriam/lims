# -*- coding: utf-8 -*-
"""Interfaces de l'add-on."""

from senaite.impress.interfaces import ISenaiteImpressLayer
from senaite.core.interfaces import ISenaiteCore


class ISenaiteTrimetaLayer(ISenaiteCore, ISenaiteImpressLayer):
    """Couche navigateur posee par profiles/default/browserlayer.xml.

    Specialise les deux couches natives presentes dans SENAITE 2.6.0.
    La resolution des vues/viewlets Trimeta ne depend ainsi pas de
    l'ordre d'enregistrement de deux couches soeurs. Le nom de la
    couche et ses permissions ZCML restent inchanges.
    """

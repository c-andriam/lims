# -*- coding: utf-8 -*-
"""C06: enrichir l'index de recherche natif sans changer ses permissions."""
import unicodedata

from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.indexers import get_field_value

# Champs metier demandes en recette. ID, lot (ClientSampleID), client
# et type d'echantillon sont deja fournis par l'indexeur natif.
SEARCH_FIELDS = ("SampleCode", "Origin")


def search_terms(values):
    """Conserve le texte original et ajoute une variante sans accents.

    Pas de regex utilisateur, de requete catalogue ni de modification
    de la valeur stockee. La tokenisation et la recherche prefixee
    restent celles du moteur natif SENAITE.
    """
    terms = []
    seen = set()
    for value in values:
        if value is None:
            continue
        text = to_text(value).strip()
        folded = u"".join(ch for ch in unicodedata.normalize("NFKD", text)
                          if not unicodedata.combining(ch))
        for term in (text, folded):
            if term and term not in seen:
                seen.add(term)
                terms.append(term)
    return terms


class SampleSearchTextProvider(object):
    """Extension IListingSearchableTextProvider (API native 2.6.0)."""

    def __init__(self, context, catalog):
        self.context = context
        self.catalog = catalog

    def __call__(self):
        return search_terms(get_field_value(self.context, name)
                            for name in SEARCH_FIELDS)

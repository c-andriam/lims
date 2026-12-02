# -*- coding: utf-8 -*-
"""C14: operateurs de secours des resultats effectivement affiches."""
from senaite.trimeta.samplefields.compat import to_text
from senaite.trimeta.samplefields.dashboard.results import CONFLICT

OPERATOR_RESULTS = (
    ("HPLCOperator", ("Vanillin", "GlucoVanillin", "VanillicAcid",
                      "PHB", "PHBAcid")),
    ("MoistureOperator", ("Moisture",)),
    ("WaterActivityOperator", ("WaterActivity",)),
)

# Ne pas attribuer un resultat annule, retire ou invalide.
RESULT_STATES = ("registered", "unassigned", "assigned",
                 "to_be_verified", "verified", "published")


def fill_missing_operators(item, per_sample, column_keywords, selected,
                           read_name):
    """Preserve AQ; fallback on selected nonempty, nonconflicting results.

    Multiple equally ranked analyses with the same value are retained.
    Names are deduplicated and sorted, without editing any source.
    """
    sample_id = item.get("_trimeta_id")
    for operator, columns in OPERATOR_RESULTS:
        if to_text(item.get(operator)).strip():
            continue
        names = set()
        for column in columns:
            for keyword in column_keywords.get(column, ()):
                result = per_sample.get(keyword)
                if not result:
                    continue
                # Same keyword preference as pick_result. Never borrow
                # an operator from another service or a conflicting retest.
                if result != CONFLICT:
                    for brain in selected.get((sample_id, keyword), ()):
                        if getattr(brain, "review_state", "") in RESULT_STATES:
                            name = to_text(read_name(brain)).strip()
                            if name:
                                names.add(name)
                break
        if names:
            item[operator] = u"; ".join(sorted(names, key=lambda n: (n.lower(), n)))
    return item

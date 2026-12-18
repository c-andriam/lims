# -*- coding: utf-8 -*-
"""Partition de presentation uniquement; ne modifie pas la configuration."""


def partition_quality_fields(config, sections, available):
    result = dict(config)
    visible = set(available)
    quality_names = set(name for _sid, _title, names in sections
                        for name in names)
    selected = set()
    for kind in ("prominent", "standard"):
        key = kind + "_fields"
        names = list(config.get(key) or ())
        if (config.get(kind + "_columns") or 0) > 0:
            selected.update(name for name in names
                            if name in quality_names and name in visible)
        result[key] = [name for name in names if name not in quality_names]
    result["quality_sections"] = [
        (sid, title, [name for name in names if name in selected])
        for sid, title, names in sections
        if any(name in selected for name in names)
    ]
    return result


def instrument_rows(checks, visible):
    """Paires de champs visibles, sans recreer de champ masque."""
    visible = set(visible)
    rows = []
    for prefix, label in checks:
        date = prefix + "CheckDate"
        conformity = prefix + "Conformity"
        if date in visible or conformity in visible:
            rows.append((label, date if date in visible else None,
                         conformity if conformity in visible else None))
    return rows


def visible_nonconformities(sections, checks, read):
    """Only inspect checks already visible to the current user."""
    names = set(prefix + "Conformity" for prefix, _label in checks)
    names.update(("HPLCBlankCheck", "SolventConformity", "C4C5Conformity", "HPLCGeneralCheck"))
    return tuple(name for _sid, _label, visible in sections for name in visible
                 if name in names and read(name) == "NOK")

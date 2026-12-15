# -*- coding: utf-8 -*-
"""Scientific analysis replacement lineage."""

from senaite.trimeta.samplefields.security.snapshot import (
    analysis_graph_fingerprint,
    object_uid,
    collect_analysis_graph,
)
from senaite.trimeta.samplefields.security.fingerprint import (
    normalize_text,
    scientific_fingerprint,
)


def resolve_lineage(analyses):
    """Validate reciprocal replacement relationships."""

    records = {}
    parents = {}
    children = {}

    for analysis in analyses:

        uid = object_uid(analysis)

        if uid in records:
            raise ValueError("Duplicate lineage UID")

        records[uid] = analysis

        parent = analysis.getRetestOf()
        child = analysis.getRawRetest()

        parents[uid] = object_uid(parent) if parent else None
        children[uid] = normalize_text(child) if child else None

        if bool(child) != bool(analysis.isRetested()):
            raise ValueError("Inconsistent retest marker")

    if not records:
        raise ValueError("Empty scientific lineage")

    links = []

    for uid in sorted(records):

        parent = parents[uid]
        child = children[uid]

        if parent is not None:
            if parent not in records or children[parent] != uid:
                raise ValueError("Invalid retest parent")

        if child is None:
            continue

        if child not in records or parents[child] != uid:
            raise ValueError("Invalid retest child")

        source = records[uid]
        replacement = records[child]

        if object_uid(source.getRequest()) != object_uid(
            replacement.getRequest()
        ):
            raise ValueError("Cross-sample replacement")

        if object_uid(source.getAnalysisService()) != object_uid(
            replacement.getAnalysisService()
        ):
            raise ValueError("Replacement service changed")

        links.append((uid, child))

    for uid in records:

        visited = set()
        current = uid

        while current is not None:

            if current in visited:
                raise ValueError("Circular replacement lineage")

            visited.add(current)
            current = children[current]

    active = tuple(
        records[uid] for uid in sorted(records)
        if children[uid] is None
    )

    historical = tuple(
        records[uid] for uid in sorted(records)
        if children[uid] is not None
    )

    if not active:
        raise ValueError("Missing active analyses")

    return active, historical, tuple(links)


def lineage_fingerprint(analyses):
    """Bind scientific data and qualified replacement links."""

    active, historical, links = resolve_lineage(analyses)

    graph = collect_analysis_graph(analyses)

    if links:
        graph["schema"] = "trimeta-analysis-graph-v4"
        graph["lineage"] = [
            {"source": source, "replacement": replacement}
            for source, replacement in links
        ]

    return scientific_fingerprint(graph)


def has_replacement_lineage(analyses):

    for item in analyses:
        getter = getattr(item, "getRawRetest", None)

        if (
            item.isRetested()
            or item.getRetestOf()
            or (callable(getter) and getter())
        ):
            return True

    return False


def current_graph_fingerprint(analyses):
    """Keep ordinary graphs at v3, binding reciprocal replacements at v4."""
    if has_replacement_lineage(analyses):
        return lineage_fingerprint(analyses)
    return analysis_graph_fingerprint(analyses)

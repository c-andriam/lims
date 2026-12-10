# -*- coding: utf-8 -*-
"""Resolve a consistent scientific sample scope."""

from bika.lims import api

from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
)


def base_object(context):
    """Resolve persistent object identity without acquisition wrappers."""
    from Acquisition import aq_base
    return aq_base(context)


def resolve_sample_analyses(sample):
    """Require agreement between containment and native catalog indexes."""

    if getattr(sample, "portal_type", None) != "AnalysisRequest":
        raise ValueError("Invalid scientific sample")

    if sample.getParentAnalysisRequest():
        raise ValueError("Unsupported partition")

    if sample.getPrimaryAnalysisRequest():
        raise ValueError("Unsupported secondary sample")

    if sample.getDescendants(all_descendants=True):
        raise ValueError("Unsupported descendants")

    sample_uid = object_uid(sample)
    sample_path = tuple(sample.getPhysicalPath())

    records = {}

    for analysis in sample.objectValues():

        if getattr(analysis, "portal_type", None) != "Analysis":
            continue

        uid = object_uid(analysis)

        if uid in records:
            raise ValueError("Duplicate contained analysis")

        if object_uid(analysis.getRequest()) != sample_uid:
            raise ValueError("Incorrect analysis parent")

        if tuple(analysis.getPhysicalPath())[:-1] != sample_path:
            raise ValueError("Incorrect analysis path")

        records[uid] = analysis

    if not records:
        raise ValueError("Empty scientific scope")

    catalog = api.get_tool("senaite_catalog_analysis")

    # Internal integrity queries only. Authorization is evaluated
    # separately against the complete scientific object scope.
    queries = (
        {
            "portal_type": "Analysis",
            "path": {"query": "/".join(sample_path)},
        },
        {
            "portal_type": "Analysis",
            "getAncestorsUIDs": sample_uid,
        },
    )

    for query in queries:

        indexed = set()

        for brain in catalog.unrestrictedSearchResults(**query):

            uid = brain.UID

            if uid in indexed:
                raise ValueError("Duplicate indexed analysis")

            if uid not in records:
                raise ValueError("Unexpected indexed analysis")

            analysis = api.get_object(brain)
            expected = records[uid]

            if getattr(analysis, "portal_type", None) != "Analysis":
                raise ValueError("Invalid indexed analysis")

            if object_uid(analysis) != uid:
                raise ValueError("Incorrect indexed UID")

            if object_uid(analysis.getRequest()) != sample_uid:
                raise ValueError("Incorrect indexed parent")

            if tuple(analysis.getPhysicalPath()) != tuple(
                expected.getPhysicalPath()
            ):
                raise ValueError("Incorrect indexed path")

            if brain.getPath() != "/".join(
                expected.getPhysicalPath()
            ):
                raise ValueError("Incorrect catalog path")

            if base_object(analysis) is not base_object(expected):
                raise ValueError("Incorrect indexed object")

            indexed.add(uid)

        if indexed != set(records):
            raise ValueError("Incomplete scientific scope")

    return tuple(
        records[uid] for uid in sorted(records)
    )


def required_verification_counts(analyses):
    """Resolve native verification requirements for each analysis."""

    from senaite.trimeta.samplefields.security.approval import (
        INTEGER_TYPES,
    )

    if not isinstance(analyses, (tuple, list)) or not analyses:
        raise ValueError("Missing scientific analyses")

    counts = {}

    for analysis in analyses:

        uid = object_uid(analysis)

        if uid in counts:
            raise ValueError("Duplicate scientific analysis")

        count = analysis.getNumberOfRequiredVerifications()

        if isinstance(count, bool):
            raise ValueError("Invalid verification requirement")

        if not isinstance(count, INTEGER_TYPES) or count < 1:
            raise ValueError("Invalid verification requirement")

        counts[uid] = count

    return counts

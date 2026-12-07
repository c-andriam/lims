# -*- coding: utf-8 -*-
"""Resolve a consistent scientific sample scope."""

from bika.lims import api

from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
)


def resolve_sample_analyses(sample):
    """Return contained analyses or reject an inconsistent scope."""

    if getattr(sample, "portal_type", None) != "AnalysisRequest":
        raise ValueError("Invalid scientific sample")

    sample_uid = object_uid(sample)

    records = {}

    for analysis in sample.objectValues():

        if getattr(analysis, "portal_type", None) != "Analysis":
            continue

        uid = object_uid(analysis)

        if uid in records:
            raise ValueError("Duplicate contained analysis")

        if object_uid(analysis.getRequest()) != sample_uid:
            raise ValueError("Incorrect analysis parent")

        records[uid] = analysis

    if not records:
        raise ValueError("Empty scientific scope")

    listed = set()

    for item in sample.getAnalyses():

        analysis = api.get_object(item)

        if getattr(analysis, "portal_type", None) != "Analysis":
            raise ValueError("Invalid listed analysis")

        uid = object_uid(analysis)

        if uid in listed:
            raise ValueError("Duplicate listed analysis")

        listed.add(uid)

    if listed != set(records):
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

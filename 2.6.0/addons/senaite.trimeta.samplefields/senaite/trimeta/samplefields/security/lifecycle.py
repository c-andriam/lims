# -*- coding: utf-8 -*-
"""Trusted scientific lifecycle operations."""

from senaite.trimeta.samplefields.security.policy import (
    valid_identity,
)
from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    read_ledger,
)
from senaite.trimeta.samplefields.security.metadata import (
    has_scientific_result,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
    analysis_graph_fingerprint,
)


class UnsupportedScientificScope(ValueError):
    """A native sample outside the qualified scientific scope."""


def authenticated_actor(manager, context):
    """Resolve an authenticated identity from the server security manager."""

    user = manager.getUser()
    actor_id = user.getId()

    if not valid_identity(actor_id):
        raise ValueError("Invalid scientific actor")

    roles = frozenset(user.getRolesInContext(context))

    if "Authenticated" not in roles or "Anonymous" in roles:
        raise ValueError("Unauthenticated scientific actor")

    return actor_id


def initialize_created_sample(sample, manager):
    """Initialize a trusted, newly created primary sample.

    Caller contract:
    - Sample creation has just succeeded in the current transaction.
    - The security manager originates from trusted server code.
    - The sample and its analyses have been fully initialized.
    - Never call this operation to reconstruct historical provenance.

    This operation does not commit the transaction.
    """

    if getattr(sample, "portal_type", None) != "AnalysisRequest":
        raise ValueError("Invalid scientific sample")

    if read_ledger(sample) is not None:
        raise ValueError("Scientific ledger already exists")

    if sample.getParentAnalysisRequest():
        raise UnsupportedScientificScope("Sample partitions are not qualified")

    if sample.getPrimaryAnalysisRequest():
        raise UnsupportedScientificScope("Secondary samples are not qualified")

    if sample.getDescendants(all_descendants=True):
        raise ValueError("Sample descendants are not qualified")

    actor_id = authenticated_actor(manager, sample)

    analyses = resolve_sample_analyses(sample)

    for analysis in analyses:
        if analysis.isRetested() or analysis.getRetestOf():
            raise ValueError("Retested analyses are not qualified")

    sample_uid = object_uid(sample)
    fingerprint = analysis_graph_fingerprint(analyses)

    return initialize(
        sample,
        sample_uid,
        fingerprint,
        actor_id,
        metadata_locks=tuple(
            object_uid(analysis)
            for analysis in analyses
            if has_scientific_result(analysis)
        ),
    )


def verify_created_sample(sample, manager):
    """Check creation evidence without reconstructing provenance."""

    if getattr(sample, "portal_type", None) != "AnalysisRequest":
        raise ValueError("Invalid scientific sample")

    if sample.getParentAnalysisRequest():
        raise UnsupportedScientificScope(
            "Sample partitions are not qualified"
        )

    if sample.getPrimaryAnalysisRequest():
        raise UnsupportedScientificScope(
            "Secondary samples are not qualified"
        )

    if sample.getDescendants(all_descendants=True):
        raise ValueError("Sample descendants are not qualified")

    actor_id = authenticated_actor(manager, sample)
    analyses = resolve_sample_analyses(sample)

    for analysis in analyses:
        if analysis.isRetested() or analysis.getRetestOf():
            raise ValueError("Retested analyses are not qualified")

    expected = (
        object_uid(sample),
        1,
        analysis_graph_fingerprint(analyses),
    )

    record = read_ledger(sample)

    if record is None:
        raise ValueError("Missing initial scientific ledger")

    if record["snapshot"] != expected:
        raise ValueError("Incorrect initial scientific snapshot")

    revisions = record.get("revisions")

    if not isinstance(revisions, tuple) or len(revisions) != 1:
        raise ValueError("Invalid initial revision history")

    revision = revisions[0]

    if (
        revision.get("snapshot") != expected
        or revision.get("actor_id") != actor_id
        or revision.get("reason") != "initialize"
    ):
        raise ValueError("Invalid initial scientific provenance")

    if record.get("approvals") != ():
        raise ValueError("Unexpected initial approval")

    if record.get("technical_verifications", ()) != ():
        raise ValueError("Unexpected initial verification")

    return expected

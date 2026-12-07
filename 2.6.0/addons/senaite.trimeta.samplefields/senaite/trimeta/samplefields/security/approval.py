# -*- coding: utf-8 -*-
"""Version-bound final approval policy."""

from senaite.trimeta.samplefields.security.policy import (
    authorize,
    valid_identity,
    valid_identities,
)
from senaite.trimeta.samplefields.security.contributors import (
    valid_revision,
)

try:
    INTEGER_TYPES = (int, long)
except NameError:
    INTEGER_TYPES = (int,)


def valid_snapshot(snapshot):
    """Validate a trusted scientific revision descriptor."""

    if not isinstance(snapshot, tuple):
        return False

    if len(snapshot) != 3:
        return False

    sample_uid, revision, fingerprint = snapshot

    return (
        valid_identity(sample_uid)
        and isinstance(revision, INTEGER_TYPES)
        and not isinstance(revision, bool)
        and revision > 0
        and valid_revision(fingerprint)
    )


def create_approval(snapshot, **facts):
    """Create approval evidence only after authorization."""

    if not valid_snapshot(snapshot):
        return None

    if "action" in facts:
        return None

    try:
        if authorize(action="final_approve", **facts) is not True:
            return None
    except (TypeError, ValueError):
        return None

    return {
        "schema": 1,
        "snapshot": snapshot,
        "actor_id": facts["actor_id"],
        "contributors": tuple(sorted(set(facts["contributors"]))),
        "technical_verifiers": tuple(
            sorted(set(facts["technical_verifiers"]))
        ),
    }


def approval_is_valid(
        approval, snapshot, state,
        contributors, technical_verifiers):

    if state not in ("verified", "published"):
        return False

    if not valid_snapshot(snapshot):
        return False

    if not isinstance(approval, dict):
        return False

    if approval.get("schema") != 1:
        return False

    recorded = approval.get("snapshot")

    if not valid_snapshot(recorded):
        return False

    if recorded != snapshot:
        return False

    actor = approval.get("actor_id")

    if not valid_identity(actor):
        return False

    if not valid_identities(contributors):
        return False

    if not valid_identities(technical_verifiers):
        return False

    previous_contributors = approval.get("contributors")
    previous_verifiers = approval.get("technical_verifiers")

    if not valid_identities(previous_contributors):
        return False

    if not valid_identities(previous_verifiers):
        return False

    contributors = set(contributors)
    verifiers = set(technical_verifiers)

    if contributors != set(previous_contributors):
        return False

    if verifiers != set(previous_verifiers):
        return False

    if actor in contributors or actor in verifiers:
        return False

    if contributors.intersection(verifiers):
        return False

    return True

# -*- coding: utf-8 -*-
"""Resolve contributors from trusted scientific revision history."""

from senaite.trimeta.samplefields.security.approval import (
    valid_snapshot,
)
from senaite.trimeta.samplefields.security.policy import (
    valid_identity,
)


def contributors_from_ledger(record, sample_uid):
    """Return contributor IDs or None for incomplete provenance."""

    if not valid_identity(sample_uid):
        return None

    if not isinstance(record, dict):
        return None

    if record.get("schema") != 1:
        return None

    current = record.get("snapshot")

    if not valid_snapshot(current):
        return None

    if current[0] != sample_uid:
        return None

    revisions = record.get("revisions")

    if not isinstance(revisions, tuple) or not revisions:
        return None

    contributors = []
    previous = None

    for number, event in enumerate(revisions, 1):

        if not isinstance(event, dict):
            return None

        snapshot = event.get("snapshot")
        actor = event.get("actor_id")
        reason = event.get("reason")

        if not valid_snapshot(snapshot):
            return None

        if snapshot[0] != sample_uid:
            return None

        if snapshot[1] != number:
            return None

        if not valid_identity(actor):
            return None

        # Older events predate explicit links. Do not backfill their history.
        if "previous_snapshot" in event and event["previous_snapshot"] != previous:
            return None

        if number == 1:
            if reason != "initialize":
                return None
        else:
            if reason not in ("data_change", "workflow_reset"):
                return None

            if reason == "data_change":
                if snapshot[2] == previous[2]:
                    return None

        if actor not in contributors:
            contributors.append(actor)

        previous = snapshot

    if previous != current:
        return None

    return tuple(contributors)

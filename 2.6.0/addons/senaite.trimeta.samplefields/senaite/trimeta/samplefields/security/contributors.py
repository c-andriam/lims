# -*- coding: utf-8 -*-
"""Pure contributor provenance validation."""

import re

from senaite.trimeta.samplefields.security.policy import (
    STRING_TYPES,
    valid_identity,
)

REVISION_PATTERN = re.compile(r"[0-9a-f]{64}\Z")


def valid_revision(value):
    return (
        isinstance(value, STRING_TYPES)
        and REVISION_PATTERN.match(value) is not None
    )


def contributors_for_revision(
        initial_revision, current_revision, changes):
    """Return contributor IDs or None if provenance is incomplete.

    Each change contains:
        (previous_revision, next_revision, actor_id)

    The initial revision and changes must originate from trusted
    server-side records.
    """

    if not valid_revision(initial_revision):
        return None

    if not valid_revision(current_revision):
        return None

    if not isinstance(changes, (list, tuple)):
        return None

    if not changes:
        return None

    previous = initial_revision
    contributors = []

    for change in changes:
        if not isinstance(change, (list, tuple)):
            return None

        if len(change) != 3:
            return None

        before, after, actor_id = change

        if not valid_revision(before):
            return None

        if not valid_revision(after):
            return None

        if before != previous:
            return None

        if before == after:
            return None

        if not valid_identity(actor_id):
            return None

        if actor_id not in contributors:
            contributors.append(actor_id)

        previous = after

    if previous != current_revision:
        return None

    return tuple(contributors)

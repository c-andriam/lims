# -*- coding: utf-8 -*-
"""Live scientific approval verification."""

import logging

from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)

from senaite.trimeta.samplefields.security.approval import (
    approval_is_valid,
)
from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
    current_approval,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
)
from senaite.trimeta.samplefields.security.lineage import (
    current_graph_fingerprint,
)

logger = logging.getLogger(
    "senaite.trimeta.samplefields.security"
)


def publication_approval_valid(
        sample, state, contributors, technical_verifiers):
    """Verify approval against current scientific data.

    State and provenance must originate from trusted server code.
    This function does not authorize publication by itself.
    """

    try:
        record = read_ledger(sample)

        if record is None:
            return False

        snapshot = record["snapshot"]

        if snapshot[0] != object_uid(sample):
            return False

        approval = current_approval(sample)

        if approval is None:
            return False

        analyses = resolve_sample_analyses(sample)

        fingerprint = current_graph_fingerprint(analyses)

        if fingerprint != snapshot[2]:
            return False

        return approval_is_valid(
            approval,
            snapshot,
            state,
            contributors,
            technical_verifiers,
        ) is True

    except ConflictError:
        raise

    except Exception:
        logger.exception(
            "Live scientific approval verification failed"
        )
        return False

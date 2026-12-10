# -*- coding: utf-8 -*-
"""Explicit conservative migration of historical metadata locks."""

import transaction

from AccessControl import Unauthorized, getSecurityManager

from senaite.trimeta.samplefields.security.ledger import (
    ATTRIBUTE,
    get_metadata_locks,
    read_ledger,
    utc_timestamp,
)
from senaite.trimeta.samplefields.security.revision import (
    capture_revision,
)


def migrate_metadata_locks(sample):
    """Migrate a trusted existing ledger without committing."""

    manager = getSecurityManager()

    if "Manager" not in manager.getUser().getRolesInContext(sample):
        raise Unauthorized("Metadata migration requires Manager")

    checkpoint = transaction.savepoint(optimistic=True)

    try:

        captured = capture_revision(sample)
        analysis_uids = frozenset(captured[2])
        actor = captured[4]
        record = captured[5]

        locks = get_metadata_locks(record)

        if not locks.issubset(analysis_uids):
            raise ValueError("Unknown historical metadata lock")

        if record.get("metadata_lock_version") == 1:
            return False

        record["metadata_lock_version"] = 1

        # Historical result values cannot be recovered from hashes.
        record["result_metadata_locks"] = tuple(sorted(analysis_uids))

        record["metadata_lock_migration"] = {
            "actor_id": actor,
            "timestamp": utc_timestamp(),
            "strategy": "conservative_all_analyses",
        }

        setattr(sample, ATTRIBUTE, record)

        if read_ledger(sample) != record:
            raise ValueError("Metadata migration persistence failed")

        return True

    except Exception:
        try:
            checkpoint.rollback()
        except Exception:
            transaction.doom()
            raise
        raise

# -*- coding: utf-8 -*-
"""Scientific revision and approval persistence."""

from copy import deepcopy
from datetime import datetime

from senaite.trimeta.samplefields.security.policy import (
    valid_identity,
)
from senaite.trimeta.samplefields.security.approval import (
    valid_snapshot,
    create_approval,
)

COA_METADATA_SCHEMA = "trimeta-coa-metadata-v4"
ATTRIBUTE = "_trimeta_scientific_ledger"


def utc_timestamp():
    return datetime.utcnow().isoformat() + "Z"


def local_attributes(context):
    """Activate persistent objects before inspecting local attributes."""
    activate = getattr(context, "_p_activate", None)

    if activate is not None:
        activate()

    return vars(context)


def get_metadata_locks(record):
    """Read persistent result locks without granting new permissions."""

    if "metadata_lock_version" in record:

        if record["metadata_lock_version"] != 1:
            raise ValueError("Unsupported metadata lock version")

        if "result_metadata_locks" not in record:
            raise ValueError("Missing versioned metadata locks")

    locks = record.get("result_metadata_locks", ())

    if not isinstance(locks, tuple):
        raise ValueError("Invalid scientific metadata locks")

    if not all(valid_identity(uid) for uid in locks):
        raise ValueError("Invalid locked analysis UID")

    if tuple(sorted(set(locks))) != locks:
        raise ValueError("Invalid scientific metadata lock ordering")

    return frozenset(locks)


def read_ledger(context):
    """Return a detached copy without modifying persistent data."""

    record = local_attributes(context).get(ATTRIBUTE)

    if record is None:
        return None

    if not isinstance(record, dict):
        raise ValueError("Invalid scientific ledger")

    if record.get("schema") != 1:
        raise ValueError("Unsupported ledger schema")

    if not valid_snapshot(record.get("snapshot")):
        raise ValueError("Invalid stored snapshot")

    get_metadata_locks(record)

    return deepcopy(record)


def initialize(context, sample_uid, fingerprint, actor_id,
               metadata_locks=None):
    """Initialize only a trusted new scientific record."""

    if ATTRIBUTE in local_attributes(context):
        raise ValueError("Ledger already exists")

    snapshot = (sample_uid, 1, fingerprint)

    if not valid_snapshot(snapshot):
        raise ValueError("Invalid initial snapshot")

    if not valid_identity(actor_id):
        raise ValueError("Invalid actor")

    record = {
        "schema": 1,
        "snapshot": snapshot,
        "revisions": (
            {
                "snapshot": snapshot,
                "actor_id": actor_id,
                "reason": "initialize",
                "timestamp": utc_timestamp(),
            },
        ),
        "approvals": (),
    }

    if metadata_locks is not None:

        record["metadata_lock_version"] = 1
        record["result_metadata_locks"] = tuple(
            sorted(set(metadata_locks))
        )

        get_metadata_locks(record)

    setattr(context, ATTRIBUTE, deepcopy(record))

    return snapshot


def require_current(context, expected_snapshot):

    record = read_ledger(context)

    if record is None:
        raise ValueError("Missing scientific ledger")

    if record["snapshot"] != expected_snapshot:
        raise ValueError("Stale scientific revision")

    return record


def advance_revision(
        context, expected_snapshot,
        fingerprint, actor_id, reason="data_change",
        metadata_locks=None, changes=(), replacement=None):

    record = require_current(
        context, expected_snapshot
    )

    if not valid_identity(actor_id):
        raise ValueError("Invalid actor")

    if reason not in ("data_change", "workflow_reset"):
        raise ValueError("Invalid revision reason")

    uid, revision, previous_hash = record["snapshot"]

    if reason == "data_change" and fingerprint == previous_hash:
        raise ValueError("No scientific change")

    snapshot = (
        uid,
        revision + 1,
        fingerprint,
    )

    if not valid_snapshot(snapshot):
        raise ValueError("Invalid new snapshot")

    event = {
        "snapshot": snapshot,
        "actor_id": actor_id,
        "reason": reason,
        "timestamp": utc_timestamp(),
        "previous_snapshot": expected_snapshot,
    }
    if changes:
        if not isinstance(changes, tuple) or replacement is not None:
            raise ValueError("Invalid scientific change details")
        seen = set()
        for analysis_uid, fields in changes:
            if (not valid_identity(analysis_uid) or analysis_uid in seen
                    or not isinstance(fields, tuple) or not fields
                    or not all(valid_identity(field) for field in fields)):
                raise ValueError("Invalid scientific change details")
            seen.add(analysis_uid)
        event["changes"] = changes
    if replacement is not None:
        action, source, target = replacement
        if (action not in ("retract", "retest") or source == target
                or not valid_identity(source) or not valid_identity(target)):
            raise ValueError("Invalid scientific replacement details")
        event["replacement"] = (action, source, target)

    if metadata_locks is not None:

        previous_locks = get_metadata_locks(record)
        new_locks = frozenset(metadata_locks)

        if not previous_locks.issubset(new_locks):
            raise ValueError("Scientific metadata lock removal denied")

        if new_locks:
            record["result_metadata_locks"] = tuple(sorted(new_locks))

        get_metadata_locks(record)

    record["snapshot"] = snapshot
    record["revisions"] += (event,)

    # Replace the whole attribute instead of mutating
    # a nested non-persistent dictionary in place.
    setattr(context, ATTRIBUTE, record)

    return snapshot


def current_approval(context):

    record = read_ledger(context)

    if record is None:
        return None

    approvals = record["approvals"]

    if not approvals:
        return None

    approval = approvals[-1]

    if approval.get("snapshot") != record["snapshot"]:
        return None

    return deepcopy(approval)


def approve(context, expected_snapshot, coa_metadata_digest=None, **facts):

    record = require_current(
        context, expected_snapshot
    )

    if current_approval(context) is not None:
        raise ValueError("Revision already approved")

    approval = create_approval(
        record["snapshot"], **facts
    )

    if approval is None:
        raise ValueError("Approval denied")

    if coa_metadata_digest is not None:
        from senaite.trimeta.samplefields.security.contributors import valid_revision
        if not valid_revision(coa_metadata_digest):
            raise ValueError("Invalid COA metadata digest")
        approval["coa_metadata_schema"] = COA_METADATA_SCHEMA
        approval["coa_metadata_digest"] = coa_metadata_digest
    approval["timestamp"] = utc_timestamp()

    record["approvals"] += (approval,)

    setattr(context, ATTRIBUTE, record)

    return deepcopy(approval)


def renew_coa_metadata(context, expected_snapshot, previous_digest,
                       coa_metadata_digest, reason, **facts):
    """Append a present-time decision; never backfill the old approval."""
    from senaite.trimeta.samplefields.security.contributors import valid_revision
    from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint
    from senaite.trimeta.samplefields.security.approval import approval_is_valid
    from senaite.trimeta.samplefields.audit import text_field

    record = require_current(context, expected_snapshot)
    previous = current_approval(context)
    if not previous or scientific_fingerprint(previous) != previous_digest:
        raise ValueError("Stale metadata decision")
    if not approval_is_valid(previous, expected_snapshot, "verified",
                             facts.get("contributors"), facts.get("technical_verifiers")):
        raise ValueError("Missing valid scientific approval")
    if not valid_revision(coa_metadata_digest):
        raise ValueError("Invalid COA metadata digest")
    if (previous.get("coa_metadata_schema") == COA_METADATA_SCHEMA
            and previous.get("coa_metadata_digest") == coa_metadata_digest):
        raise ValueError("Metadata already approved")
    reason = text_field(reason, 2000, True)
    approval = create_approval(expected_snapshot, **facts)
    if approval is None:
        raise ValueError("Metadata review denied")
    approval.update(coa_metadata_schema=COA_METADATA_SCHEMA,
                    coa_metadata_digest=coa_metadata_digest,
                    timestamp=utc_timestamp(), reason=reason,
                    decision="coa_metadata_review",
                    previous_approval_digest=previous_digest)
    record["approvals"] += (approval,)
    setattr(context, ATTRIBUTE, record)
    return deepcopy(approval)


def record_technical_verification(
        context, expected_snapshot, analysis_uid, actor_id):
    """Record a trusted technical verification for a revision."""

    from senaite.trimeta.samplefields.security.provenance import (
        contributors_from_ledger,
    )

    record = require_current(context, expected_snapshot)

    if not valid_identity(analysis_uid):
        raise ValueError("Invalid analysis UID")

    if not valid_identity(actor_id):
        raise ValueError("Invalid verifier")

    contributors = contributors_from_ledger(
        record, expected_snapshot[0]
    )

    if not contributors or actor_id in contributors:
        raise ValueError("Technical verification denied")

    if current_approval(context) is not None:
        raise ValueError("Revision already approved")

    events = record.get("technical_verifications", ())

    if not isinstance(events, tuple):
        raise ValueError("Invalid verification history")

    for event in events:
        if not isinstance(event, dict):
            raise ValueError("Invalid verification event")

        if (
            event.get("snapshot") == expected_snapshot
            and event.get("analysis_uid") == analysis_uid
            and event.get("actor_id") == actor_id
        ):
            raise ValueError("Duplicate technical verification")

    event = {
        "snapshot": expected_snapshot,
        "analysis_uid": analysis_uid,
        "actor_id": actor_id,
        "timestamp": utc_timestamp(),
    }

    record["technical_verifications"] = events + (event,)

    setattr(context, ATTRIBUTE, record)

    return deepcopy(event)


def current_technical_verifiers(context, analysis_uids, required_counts):
    """Return verifier IDs only when all required analyses are covered."""

    from senaite.trimeta.samplefields.security.policy import (
        valid_identities,
    )
    from senaite.trimeta.samplefields.security.provenance import (
        contributors_from_ledger,
    )

    if not valid_identities(analysis_uids):
        return None

    required = set(analysis_uids)

    if len(required) != len(analysis_uids):
        return None

    record = read_ledger(context)

    if record is None:
        return None

    current = record["snapshot"]

    contributors = contributors_from_ledger(
        record, current[0]
    )

    if not contributors:
        return None

    revisions = set(
        event["snapshot"]
        for event in record["revisions"]
    )

    events = record.get("technical_verifications", ())

    if not isinstance(events, tuple):
        return None

    from senaite.trimeta.samplefields.security.approval import (
        INTEGER_TYPES,
    )

    if not isinstance(required_counts, dict):
        return None

    if set(required_counts) != required:
        return None

    for count in required_counts.values():
        if isinstance(count, bool):
            return None
        if not isinstance(count, INTEGER_TYPES) or count < 1:
            return None

    covered = dict((uid, set()) for uid in required)
    verifiers = set()
    seen = set()

    for event in events:

        if not isinstance(event, dict):
            return None

        snapshot = event.get("snapshot")
        uid = event.get("analysis_uid")
        actor = event.get("actor_id")

        if not valid_snapshot(snapshot):
            return None

        if snapshot not in revisions:
            return None

        if not valid_identity(uid):
            return None

        if not valid_identity(actor):
            return None

        key = (snapshot, uid, actor)

        if key in seen:
            return None

        seen.add(key)

        if snapshot != current:
            continue

        if uid not in required or actor in contributors:
            return None

        covered[uid].add(actor)
        verifiers.add(actor)

    for uid in required:
        if len(covered[uid]) < required_counts[uid]:
            return None

    return tuple(sorted(verifiers))

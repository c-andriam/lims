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

ATTRIBUTE = "_trimeta_scientific_ledger"


def utc_timestamp():
    return datetime.utcnow().isoformat() + "Z"


def local_attributes(context):
    """Activate persistent objects before inspecting local attributes."""
    activate = getattr(context, "_p_activate", None)

    if activate is not None:
        activate()

    return vars(context)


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

    return deepcopy(record)


def initialize(context, sample_uid, fingerprint, actor_id):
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
        fingerprint, actor_id, reason="data_change"):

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
    }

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


def approve(context, expected_snapshot, **facts):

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

    approval["timestamp"] = utc_timestamp()

    record["approvals"] += (approval,)

    setattr(context, ATTRIBUTE, record)

    return deepcopy(approval)

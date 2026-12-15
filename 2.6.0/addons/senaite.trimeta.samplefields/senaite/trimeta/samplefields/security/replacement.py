# -*- coding: utf-8 -*-
"""Atomic scientific analysis replacement."""

import transaction

from Acquisition import aq_base
from AccessControl import Unauthorized, getSecurityManager
from bika.lims import api
from bika.lims.interfaces import IAnalysisRequestRetest
from bika.lims.workflow import isTransitionAllowed

from senaite.trimeta.samplefields.security.lifecycle import (
    authenticated_actor,
)
from senaite.trimeta.samplefields.security.ledger import (
    advance_revision,
    get_metadata_locks,
    read_ledger,
)
from senaite.trimeta.samplefields.security.lineage import (
    resolve_lineage,
    lineage_fingerprint,
)
from senaite.trimeta.samplefields.security.metadata import (
    capture_metadata_state,
)
from senaite.trimeta.samplefields.security.provenance import (
    contributors_from_ledger,
)
from senaite.trimeta.samplefields.security.resolver import (
    protect_read,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
)
from senaite.trimeta.samplefields.security.snapshot import (
    collect_analysis,
    object_uid,
)


def replace_analysis(source, action, mutation):
    """Execute a trusted native replacement and advance its ledger."""

    expected_states = {
        "retract": "retracted",
        "retest": "verified",
    }

    if action not in expected_states or not callable(mutation):
        raise ValueError("Invalid scientific replacement")

    active_transaction = transaction.get()

    if active_transaction.isDoomed():
        raise ValueError("Scientific transaction is doomed")

    checkpoint = transaction.savepoint(optimistic=True)

    try:

        sample = source.getRequest()
        manager = getSecurityManager()
        actor = authenticated_actor(manager, sample)
        uid = object_uid(source)

        if IAnalysisRequestRetest.providedBy(sample):
            raise Unauthorized("Sample retests are not qualified")

        protect_read(sample)

        analyses = resolve_sample_analyses(sample)
        active, historical, links = resolve_lineage(analyses)

        if uid not in {object_uid(item) for item in active}:
            raise Unauthorized("Only an active analysis may be replaced")
        for item in historical:
            if api.get_workflow_status_of(item) not in ("retracted", "verified"):
                raise Unauthorized("Unexpected historical state")

        # Mixed retract/retest chains do not consistently promote the
        # sample in SENAITE 2.6.0. Limit extension to one proven chain.
        if links:
            parents = dict((child, parent) for parent, child in links)
            ancestors = set()
            cursor = uid
            while cursor in parents:
                cursor = parents[cursor]
                ancestors.add(cursor)
            if len(ancestors) != len(links):
                raise Unauthorized("Independent replacement chains not qualified")
            if any(api.get_workflow_status_of(item) != expected_states[action]
                   for item in historical):
                raise Unauthorized("Mixed replacement chain not qualified")

        before = dict(
            (object_uid(item), item) for item in analyses
        )

        if uid not in before:
            raise Unauthorized("Source outside scientific scope")

        if aq_base(before[uid]) is not aq_base(source):
            raise Unauthorized("Incorrect scientific source")

        for item in (sample,) + analyses:
            protect_read(item)

            if not manager.checkPermission("View", item):
                raise Unauthorized("Scientific scope access denied")

        if not api.is_active(sample):
            raise Unauthorized("Inactive scientific sample")

        if api.get_workflow_status_of(source) != "to_be_verified":
            raise Unauthorized("Replacement state not qualified")

        if not isTransitionAllowed(source, action):
            raise Unauthorized("Native replacement denied")

        record = read_ledger(sample)

        if record is None:
            raise ValueError("Missing scientific ledger")

        expected = record["snapshot"]

        if expected[0] != object_uid(sample):
            raise ValueError("Incorrect scientific sample UID")

        if expected[2] != lineage_fingerprint(analyses):
            raise ValueError("Stale scientific fingerprint")

        if not contributors_from_ledger(record, expected[0]):
            raise ValueError("Incomplete scientific provenance")

        if record.get("metadata_lock_version") != 1:
            raise Unauthorized("Scientific metadata migration required")

        locks = set(get_metadata_locks(record))

        if not all(object_uid(item) in locks for item in historical):
            raise ValueError("Historical metadata lock missing")
        if not locks.issubset(before):
            raise ValueError("Invalid historical metadata locks")

        metadata = capture_metadata_state(analyses)

        if metadata[uid][4]:
            raise Unauthorized("Calculated replacement not qualified")

        if not metadata[uid][0]:
            raise ValueError("Missing original scientific result")

        data = dict(
            (key, collect_analysis(item))
            for key, item in before.items()
        )

        states = dict(
            (key, api.get_workflow_status_of(item))
            for key, item in before.items()
        )

        for item in analyses:
            calculation = item.getCalculation()
            if calculation is not None:
                protect_read(calculation)

        worksheet = source.getWorksheet()
        if worksheet is not None:
            protect_read(worksheet)
            slot = worksheet.get_slot_position_for(source)
            if not slot:
                raise ValueError("Missing source worksheet position")

        response = mutation()

        if transaction.get() is not active_transaction:
            raise RuntimeError("Replacement changed transaction")

        if active_transaction.isDoomed():
            raise ValueError("Scientific transaction is doomed")

        if authenticated_actor(getSecurityManager(), sample) != actor:
            raise ValueError("Scientific replacement actor changed")

        if read_ledger(sample) != record:
            raise ValueError("Ledger modified during replacement")

        analyses_after = resolve_sample_analyses(sample)

        after = dict(
            (object_uid(item), item)
            for item in analyses_after
        )

        if not set(before).issubset(after):
            raise ValueError("Original scientific analysis removed")

        added = set(after) - set(before)

        if len(added) != 1:
            raise ValueError("Unexpected replacement scope")

        replacement_uid = added.pop()
        replacement = after[replacement_uid]
        if worksheet is not None:
            if (aq_base(replacement.getWorksheet()) is not aq_base(worksheet)
                    or worksheet.get_slot_position_for(replacement) != slot):
                raise ValueError("Replacement worksheet position changed")

        active, historical, links_after = resolve_lineage(
            analyses_after
        )

        expected_links = tuple(sorted(links + ((uid, replacement_uid),)))
        if links_after != expected_links:
            raise ValueError("Unexpected replacement lineage")

        for key in before:

            if aq_base(before[key]) is not aq_base(after[key]):
                raise ValueError("Original object replaced")

            if collect_analysis(after[key]) != data[key]:
                raise ValueError("Original scientific data modified")

            state = api.get_workflow_status_of(after[key])

            expected_state = (
                expected_states[action]
                if key == uid else states[key]
            )

            if state != expected_state:
                raise ValueError("Unexpected workflow state")

        if api.get_workflow_status_of(replacement) != "assigned":
            raise ValueError("Replacement state not qualified")

        metadata_after = capture_metadata_state(analyses_after)

        for key in before:
            if metadata_after[key] != metadata[key]:
                raise ValueError("Original metadata modified")

        if metadata_after[replacement_uid][0]:
            raise ValueError("Replacement contains a result")

        if metadata_after[replacement_uid][4]:
            raise ValueError("Calculated replacement not qualified")

        if metadata_after[replacement_uid][1:4] != metadata[uid][1:4]:
            raise ValueError("Replacement metadata changed")

        locks.add(uid)

        fingerprint = lineage_fingerprint(analyses_after)

        snapshot = advance_revision(
            sample,
            expected,
            fingerprint,
            actor,
            reason="data_change",
            metadata_locks=frozenset(locks),
            replacement=(action, uid, replacement_uid),
        )

        return response, snapshot

    except Exception:
        try:
            checkpoint.rollback()
        except Exception:
            transaction.doom()
            raise

        raise

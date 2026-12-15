# -*- coding: utf-8 -*-
"""Transactional scientific data revision management."""

import transaction

from AccessControl import getSecurityManager
from bika.lims.interfaces import IAnalysisRequestRetest

from senaite.trimeta.samplefields.security.lifecycle import (
    authenticated_actor,
)
from senaite.trimeta.samplefields.security.ledger import (
    advance_revision,
    read_ledger,
)
from senaite.trimeta.samplefields.security.metadata import (
    capture_metadata_state,
    validate_metadata_transition,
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
    analysis_graph_fingerprint,
    object_uid,
)



from bika.lims import api

from senaite.trimeta.samplefields.security.lineage import (
    resolve_lineage,
    lineage_fingerprint,
)
from senaite.trimeta.samplefields.security.snapshot import (
    collect_analysis,
)


def has_replacement_lineage(analyses):

    for item in analyses:
        getter = getattr(item, "getRawRetest", None)

        if (
            item.isRetested()
            or item.getRetestOf()
            or (callable(getter) and getter())
        ):
            return True

    return False


def capture_replacement_history(analyses):

    if not has_replacement_lineage(analyses):
        return (), {}

    active, historical, links = resolve_lineage(analyses)

    evidence = {}

    for item in historical:

        state = api.get_workflow_status_of(item)

        if state not in ("retracted", "verified"):
            raise ValueError("Invalid historical analysis state")

        evidence[object_uid(item)] = (
            collect_analysis(item),
            state,
        )

    return links, evidence


def protected_scientific_snapshot(sample):
    """Read a qualified scientific graph with conflict protection."""

    if IAnalysisRequestRetest.providedBy(sample):
        raise ValueError("Sample retests are not qualified")

    protect_read(sample)

    analyses = resolve_sample_analyses(sample)

    for analysis in analyses:

        protect_read(analysis)

        calculation = analysis.getCalculation()

        if calculation is not None:
            protect_read(calculation)

    return (
        object_uid(sample),
        tuple(object_uid(item) for item in analyses),

        lineage_fingerprint(analyses)
        if has_replacement_lineage(analyses)
        else analysis_graph_fingerprint(analyses),
    )


def capture_revision(sample):
    """Capture trusted scientific evidence before any mutation."""

    actor_id = authenticated_actor(
        getSecurityManager(), sample
    )

    uid, analysis_uids, fingerprint = (
        protected_scientific_snapshot(sample)
    )

    record = read_ledger(sample)

    if record is None:
        raise ValueError("Missing scientific ledger")

    expected = record["snapshot"]

    if expected[0] != uid:
        raise ValueError("Incorrect scientific sample UID")

    if expected[2] != fingerprint:
        raise ValueError("Untracked scientific modification")

    if not contributors_from_ledger(record, uid):
        raise ValueError("Incomplete scientific provenance")

    return (
        sample,
        uid,
        analysis_uids,
        fingerprint,
        actor_id,
        record,
    )


def prepare_revision(captured):
    """Validate a mutation before writing its new revision."""

    (
        sample,
        uid,
        analysis_uids,
        fingerprint,
        actor_id,
        record,
    ) = captured

    if authenticated_actor(
        getSecurityManager(), sample
    ) != actor_id:
        raise ValueError("Scientific contributor changed")

    if read_ledger(sample) != record:
        raise ValueError(
            "Scientific ledger modified during mutation"
        )

    new_uid, new_analysis_uids, new_fingerprint = (
        protected_scientific_snapshot(sample)
    )

    if new_uid != uid:
        raise ValueError("Scientific sample UID changed")

    if new_analysis_uids != analysis_uids:
        raise ValueError(
            "Scientific graph membership changed"
        )

    return (
        sample,
        record["snapshot"],
        new_fingerprint,
        actor_id,
    )


def apply_scientific_mutations(samples, mutation):
    """Apply a trusted multi-sample scientific mutation.

    Caller contracts:
    - Native permissions have already been checked.
    - All affected scientific samples are explicitly supplied.
    - Mutation is trusted server-side code.
    - Mutation never commits or aborts the transaction.
    - Mutation raises on failure.

    No additional permissions are granted.
    No transaction is committed by this operation.
    """

    if not callable(mutation):
        raise ValueError("Invalid scientific mutation")

    if not isinstance(samples, (list, tuple)) or not samples:
        raise ValueError("Missing scientific samples")

    active_transaction = transaction.get()

    if active_transaction.isDoomed():
        raise ValueError("Scientific transaction is doomed")

    checkpoint = transaction.savepoint(optimistic=True)

    try:
        captured = []
        metadata_before = []
        history_before = []
        seen = set()

        for sample in samples:

            item = capture_revision(sample)

            uid = item[1]

            if uid in seen:
                raise ValueError("Duplicate scientific sample")

            seen.add(uid)
            captured.append(item)


            history_before.append(
                capture_replacement_history(
                    resolve_sample_analyses(sample)
                )
            )

            metadata_before.append(
                capture_metadata_state(
                    resolve_sample_analyses(sample)
                )
            )

        # All samples must pass validation before any mutation.
        actors = set(item[4] for item in captured)

        if len(actors) != 1:
            raise ValueError("Inconsistent scientific actors")

        mutation_result = mutation()

        if transaction.get() is not active_transaction:
            raise RuntimeError(
                "Scientific mutation changed transaction"
            )

        if active_transaction.isDoomed():
            raise ValueError("Scientific transaction is doomed")

        # Validate all scopes before advancing any ledger.
        prepared = [
            prepare_revision(item)
            for item in captured
        ]


        for previous, item in zip(history_before, captured):

            current = capture_replacement_history(
                resolve_sample_analyses(item[0])
            )

            if previous != current:
                raise ValueError(
                    "Historical scientific evidence changed"
                )

        metadata_locks = [
            validate_metadata_transition(
                previous,
                capture_metadata_state(
                    resolve_sample_analyses(item[0])
                ),
                item[5],
            )
            for previous, item in zip(metadata_before, captured)
        ]

        snapshots = []

        for prepared_item, locks in zip(prepared, metadata_locks):

            sample, expected, fingerprint, actor = prepared_item

            if expected[2] == fingerprint:
                snapshots.append(expected)
                continue

            snapshots.append(
                advance_revision(
                    sample,
                    expected,
                    fingerprint,
                    actor,
                    reason="data_change",
                    metadata_locks=locks,
                )
            )

        return mutation_result, tuple(snapshots)

    except Exception:
        try:
            checkpoint.rollback()
        except Exception:
            transaction.doom()
            raise

        raise


def apply_scientific_mutation(sample, mutation):
    """Preserve the single-sample transactional interface."""

    result, snapshots = apply_scientific_mutations(
        (sample,),
        mutation,
    )

    return result, snapshots[0]

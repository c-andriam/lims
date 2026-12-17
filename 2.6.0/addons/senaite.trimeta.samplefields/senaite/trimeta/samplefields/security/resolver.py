# -*- coding: utf-8 -*-
"""Resolve scientific authorization facts from trusted server objects."""

import logging

from Acquisition import aq_base
from AccessControl import getSecurityManager
from bika.lims import api
from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.native import (
    denied_facts,
    read_native_facts,
)
from senaite.trimeta.samplefields.security.scope import (
    check_object_scope,
)
from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
    required_verification_counts,
)
from senaite.trimeta.samplefields.security.snapshot import (
    object_uid,
)
from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
    current_technical_verifiers,
    current_approval,
)
from senaite.trimeta.samplefields.security.provenance import (
    contributors_from_ledger,
)
from senaite.trimeta.samplefields.security.publication import (
    publication_approval_valid,
)


from senaite.trimeta.samplefields.security.lineage import (
    resolve_lineage,
    current_graph_fingerprint,
    has_replacement_lineage,
)


logger = logging.getLogger(
    "senaite.trimeta.samplefields.security"
)


def resolve_context(context, transition_id, action, metadata_review=False):
    """Resolve authorization without trusting submitted request facts."""

    try:
        return _resolve_context(
            getSecurityManager(),
            context,
            transition_id,
            action,
            metadata_review=metadata_review,
        )

    except ConflictError:
        raise

    except Exception:
        logger.exception("Scientific authorization resolution failed")
        return denied_facts()


def protect_read(context):
    """Require a read dependency to remain current through transaction commit."""
    obj = aq_base(context)
    obj._p_activate()
    obj._p_jar.readCurrent(obj)


def _resolve_context(manager, context, transition_id, action, metadata_review=False):

    facts = read_native_facts(
        manager, context, action, transition_id
    )

    if (
        not facts["authenticated"]
        or not facts["native_allowed"]
        or not facts["capabilities"]
    ):
        return facts

    portal_type = getattr(context, "portal_type", None)

    if action == "technical_verify":

        if portal_type != "Analysis":
            return denied_facts()

        if transition_id not in ("verify", "multi_verify"):
            return denied_facts()

        sample = context.getRequest()

    elif action in ("final_approve", "publish"):

        if portal_type != "AnalysisRequest":
            return denied_facts()

        sample = context

    else:
        return denied_facts()

    protect_read(sample)
    analyses = resolve_sample_analyses(sample)
    for analysis in analyses:
        protect_read(analysis)
        calculation = analysis.getCalculation()
        if calculation is not None:
            protect_read(calculation)

    # Partitions and retests require separate qualification.
    if sample.getParentAnalysisRequest():
        return denied_facts()

    if sample.getDescendants(all_descendants=True):
        return denied_facts()

    if not check_object_scope(
        manager, (sample,) + analyses
    ):
        return denied_facts()

    facts["scope_allowed"] = True


    has_lineage = has_replacement_lineage(analyses)

    active_analyses = analyses

    if has_lineage:

        active_analyses, historical, links = resolve_lineage(
            analyses
        )

        historical_uids = set(
            object_uid(item) for item in historical
        )

        for item in historical:

            if api.get_workflow_status_of(item) not in (
                "retracted", "verified"
            ):
                return denied_facts()

        for item in active_analyses:

            if any(
                object_uid(dependency) in historical_uids
                for dependency in item.getDependencies()
            ):
                return denied_facts()

    states = {}

    for analysis in active_analyses:

        uid = object_uid(analysis)
        state = api.get_workflow_status_of(analysis)

        if state in ("cancelled", "retracted", "rejected"):
            return denied_facts()

        states[uid] = state

    record = read_ledger(sample)

    if record is None:
        return denied_facts()

    snapshot = record["snapshot"]
    sample_uid = object_uid(sample)

    if snapshot[0] != sample_uid:
        return denied_facts()


    fingerprint = current_graph_fingerprint(analyses)

    if snapshot[2] != fingerprint:
        return denied_facts()


    contributors = contributors_from_ledger(
        record, sample_uid
    )

    if not contributors:
        return denied_facts()

    facts["contributors"] = contributors

    requirements = required_verification_counts(active_analyses)

    sample_state = api.get_workflow_status_of(sample)

    if action == "technical_verify":

        uid = object_uid(context)

        if uid not in states:
            return denied_facts()

        if current_approval(sample) is not None:
            return denied_facts()

        events = record.get("technical_verifications", ())

        if not isinstance(events, tuple):
            return denied_facts()

        for event in events:

            if not isinstance(event, dict):
                return denied_facts()

            if (
                event.get("snapshot") == snapshot
                and event.get("analysis_uid") == uid
                and event.get("actor_id") == facts["actor_id"]
            ):
                return denied_facts()

        facts["state_allowed"] = (
            sample_state in ("sample_received", "to_be_verified")
            and states[uid] == "to_be_verified"
        )

        return facts

    verifiers = current_technical_verifiers(
        sample, tuple(states), requirements
    )

    if not verifiers:
        return denied_facts()

    facts["technical_verifiers"] = verifiers

    if action == "final_approve":

        if metadata_review:
            # A fresh metadata decision, not a new technical verification.
            facts["state_allowed"] = (
                sample_state in ("verified", "published")
                and all(state in ("verified", "published") for state in states.values())
                and publication_approval_valid(sample, sample_state, contributors, verifiers)
            )
            return facts

        facts["state_allowed"] = (
            sample_state == "verified"
            and all(
                state == "verified"
                for state in states.values()
            )
            and current_approval(sample) is None
        )

        return facts

    expected_states = {
        "publish": "verified",
        "republish": "published",
    }

    expected = expected_states.get(transition_id)

    facts["state_allowed"] = (
        expected is not None
        and sample_state == expected
        and all(
            state in ("verified", "published")
            for state in states.values()
        )
    )

    facts["approval_valid"] = publication_approval_valid(
        sample,
        sample_state,
        contributors,
        verifiers,
    )

    return facts

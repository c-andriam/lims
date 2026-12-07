# -*- coding: utf-8 -*-
"""Scientific workflow enforcement."""

import logging

from AccessControl import Unauthorized
from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.guards import (
    PROTECTED_TRANSITIONS,
    WorkflowGuard,
)
from senaite.trimeta.samplefields.security.resolver import (
    resolve_context,
)

logger = logging.getLogger(
    "senaite.trimeta.samplefields.security"
)


def before_scientific_transition(context, event):
    """Reject unauthorized protected workflow transitions."""

    transition = event.transition

    if transition is None:
        return

    enforce_transition(context, transition.id)


def before_workflow_action(event):
    """Check authorization before CMFCore invokes the workflow."""

    enforce_transition(event.object, event.action)


def enforce_transition(context, transition_id):
    """Enforce the shared scientific authorization policy."""

    portal_type = getattr(context, "portal_type", None)

    protected = PROTECTED_TRANSITIONS.get(portal_type, {})

    if transition_id not in protected:
        return

    try:
        guard = WorkflowGuard(context, resolve_context)
        allowed = guard.guard(transition_id)

    except ConflictError:
        raise

    except Exception:
        logger.exception("Scientific transition check failed")
        allowed = False

    if allowed is not True:
        logger.warning(
            "Trimeta denied transition %s on %s",
            transition_id,
            portal_type,
        )

        raise Unauthorized(
            "Trimeta: scientific transition denied"
        )

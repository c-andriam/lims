# -*- coding: utf-8 -*-
"""Scientific workflow enforcement."""

import logging

from plone.browserlayer.interfaces import ILocalBrowserLayerType
from zope.component import getSiteManager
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


def guard_site_publication(sample, transition_id):
    if transition_id not in ("prepublish", "publish", "republish"):
        return
    manager = getSiteManager(sample)
    if manager.queryUtility(ILocalBrowserLayerType,
                            name="senaite.trimeta.samplefields") is None:
        return
    enforce_transition(sample, transition_id)


def before_sample_publication(sample, event):
    if event.transition is not None:
        guard_site_publication(sample, event.transition.id)


def before_publication_action(event):
    if getattr(event.object, "portal_type", None) == "AnalysisRequest":
        guard_site_publication(event.object, event.action)


def _technical_action(analysis, event):
    if analysis.portal_type != "Analysis" or event.transition is None:
        return False
    if event.transition.id not in ("verify", "multi_verify"):
        return False
    return getSiteManager(analysis).queryUtility(
        ILocalBrowserLayerType, name="senaite.trimeta.samplefields"
    ) is not None


def before_verification(analysis, event):
    """Authorize the actual workflow transition on a Trimeta site."""
    from .ledger import read_ledger
    from .policy import authorize
    from .snapshot import object_uid

    if not _technical_action(analysis, event):
        return
    facts = resolve_context(analysis, event.transition.id, "technical_verify")
    if not authorize(action="technical_verify", **facts):
        raise Unauthorized("Independent technical verification required")
    # DCWorkflow passes the same kwargs to both events. Always overwrite
    # any supplied value. Never record a decision before native success.
    event.kwargs["_trimeta_verification"] = (
        object_uid(analysis), facts["actor_id"],
        read_ledger(analysis.getRequest())["snapshot"],
    )


def after_verification(analysis, event):
    """Keep workflow and evidence atomic even if a caller catches an error."""
    import transaction
    from AccessControl import getSecurityManager
    from bika.lims import api
    from .ledger import record_technical_verification
    from .snapshot import object_uid

    if not _technical_action(analysis, event):
        return
    try:
        uid, actor, snapshot = event.kwargs.pop("_trimeta_verification")
        expected = {"verify": "verified", "multi_verify": "to_be_verified"}
        if (object_uid(analysis) != uid or
                getSecurityManager().getUser().getId() != actor or
                api.get_workflow_status_of(analysis) != expected[event.transition.id]):
            raise Unauthorized("Unexpected technical transition")
        record_technical_verification(
            analysis.getRequest(), snapshot, uid, actor)
    except Exception:
        transaction.doom()
        raise

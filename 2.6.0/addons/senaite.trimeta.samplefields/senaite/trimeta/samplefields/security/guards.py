# -*- coding: utf-8 -*-
"""Workflow authorization boundary for Trimeta."""

from senaite.trimeta.samplefields.security.policy import authorize


PROTECTED_TRANSITIONS = {
    "Analysis": {
        "verify": "technical_verify",
        "multi_verify": "technical_verify",
        "retest": "technical_verify",
    },
    "DuplicateAnalysis": {
        "verify": "technical_verify",
        "multi_verify": "technical_verify",
    },
    "ReferenceAnalysis": {
        "verify": "technical_verify",
        "multi_verify": "technical_verify",
    },
    "AnalysisRequest": {
        "prepublish": "publish",
        "publish": "publish",
        "republish": "publish",
    },
}


class WorkflowGuard(object):
    """Additional guard; native guards remain authoritative."""

    def __init__(self, context, resolve_context=None):
        self.context = context
        self.resolve_context = resolve_context

    def guard(self, transition_id):
        portal_type = getattr(self.context, "portal_type", None)

        if portal_type not in PROTECTED_TRANSITIONS:
            return False

        action = PROTECTED_TRANSITIONS[portal_type].get(transition_id)

        if action is None:
            # Unrestricted by this adapter, not by SENAITE itself.
            return True

        if not callable(self.resolve_context):
            return False

        try:
            facts = self.resolve_context(
                self.context,
                transition_id,
                action,
            )

            if not isinstance(facts, dict):
                return False

            return authorize(action=action, **facts) is True

        except (TypeError, ValueError, LookupError):
            return False

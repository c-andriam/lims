# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.guards import (
    WorkflowGuard,
)


class Context(object):

    def __init__(self, portal_type):
        self.portal_type = portal_type


class TestSecurityGuards(unittest.TestCase):

    def guard(self, portal_type, transition, **changes):

        def resolve(context, transition_id, action):
            facts = {
                "actor_id": "TECH-001",
                "capabilities": (
                    "verify_technical",
                    "publish_coa",
                ),
                "authenticated": True,
                "native_allowed": True,
                "scope_allowed": True,
                "state_allowed": True,
                "contributors": ("ANA-001",),
                "approval_valid": True,
            }

            facts.update(changes)
            return facts

        adapter = WorkflowGuard(
            Context(portal_type),
            resolve,
        )

        return adapter.guard(transition)

    def test_technical_verify(self):
        self.assertTrue(self.guard("Analysis", "verify"))

    def test_multi_verify(self):
        self.assertTrue(self.guard("Analysis", "multi_verify"))

    def test_retest(self):
        self.assertTrue(self.guard("Analysis", "retest"))

    def test_self_verification_denied(self):
        self.assertFalse(self.guard(
            "Analysis", "verify", actor_id="ANA-001"
        ))

    def test_duplicate_analysis(self):
        self.assertTrue(self.guard(
            "DuplicateAnalysis", "verify"
        ))

    def test_reference_analysis(self):
        self.assertTrue(self.guard(
            "ReferenceAnalysis", "verify"
        ))

    def test_publish_approved(self):
        self.assertTrue(self.guard(
            "AnalysisRequest", "publish"
        ))

    def test_prepublish_without_approval(self):
        self.assertFalse(self.guard(
            "AnalysisRequest", "prepublish",
            approval_valid=False
        ))

    def test_publish_without_approval(self):
        self.assertFalse(self.guard(
            "AnalysisRequest", "publish",
            approval_valid=False
        ))

    def test_republish_without_approval(self):
        self.assertFalse(self.guard(
            "AnalysisRequest", "republish",
            approval_valid=False
        ))

    def test_native_permission_denied(self):
        self.assertFalse(self.guard(
            "AnalysisRequest", "publish",
            native_allowed=False
        ))

    def test_scope_denied(self):
        self.assertFalse(self.guard(
            "Analysis", "verify", scope_allowed=False
        ))

    def test_missing_resolver_denied(self):
        adapter = WorkflowGuard(Context("Analysis"))
        self.assertIs(adapter.guard("verify"), False)

    def test_invalid_resolver_denied(self):
        adapter = WorkflowGuard(
            Context("Analysis"),
            lambda *args: None
        )
        self.assertIs(adapter.guard("verify"), False)

    def test_unknown_context_denied(self):
        self.assertFalse(self.guard("Unknown", "verify"))

    def test_native_sample_verification_preserved(self):
        self.assertTrue(self.guard(
            "AnalysisRequest", "verify"
        ))

    def test_native_submission_preserved(self):
        self.assertTrue(self.guard(
            "Analysis", "submit"
        ))

    def test_action_override_denied(self):
        self.assertFalse(self.guard(
            "Analysis", "verify", action="publish"
        ))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityGuards
    )

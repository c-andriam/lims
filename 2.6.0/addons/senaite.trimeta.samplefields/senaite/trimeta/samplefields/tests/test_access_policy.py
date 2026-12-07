# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.policy import authorize


class TestAccessPolicy(unittest.TestCase):

    def decision(self, **changes):
        context = {
            "action": "technical_verify",
            "actor_id": "TECH-001",
            "capabilities": ("verify_technical",),
            "authenticated": True,
            "native_allowed": True,
            "scope_allowed": True,
            "state_allowed": True,
            "contributors": ("ANA-001",),
        }

        context.update(changes)
        return authorize(**context)

    def test_technical_verification(self):
        self.assertIs(self.decision(), True)

    def test_unknown_action(self):
        self.assertIs(self.decision(action="unknown"), False)

    def test_anonymous_user(self):
        self.assertFalse(self.decision(authenticated=False))

    def test_missing_identity(self):
        self.assertFalse(self.decision(actor_id=None))

    def test_missing_capability(self):
        self.assertFalse(self.decision(capabilities=()))

    def test_native_permission_denied(self):
        self.assertFalse(self.decision(native_allowed=False))

    def test_scope_denied(self):
        self.assertFalse(self.decision(scope_allowed=False))

    def test_invalid_workflow_state(self):
        self.assertFalse(self.decision(state_allowed=False))

    def test_self_verification(self):
        self.assertFalse(self.decision(actor_id="ANA-001"))

    def test_missing_contributors(self):
        self.assertFalse(self.decision(contributors=()))

    def test_invalid_boolean(self):
        self.assertFalse(self.decision(native_allowed="False"))
        self.assertFalse(self.decision(scope_allowed=1))

    def test_invalid_capability_collection(self):
        self.assertFalse(
            self.decision(capabilities="verify_technical")
        )

    def test_final_approval(self):
        self.assertTrue(self.decision(
            action="final_approve",
            actor_id="LAB-001",
            capabilities=("approve_final",),
            technical_verifiers=("TECH-001",),
        ))

    def test_final_approval_by_contributor(self):
        self.assertFalse(self.decision(
            action="final_approve",
            actor_id="ANA-001",
            capabilities=("approve_final",),
            technical_verifiers=("TECH-001",),
        ))

    def test_final_approval_by_technical_verifier(self):
        self.assertFalse(self.decision(
            action="final_approve",
            capabilities=("approve_final",),
            technical_verifiers=("TECH-001",),
        ))

    def test_missing_technical_verification(self):
        self.assertFalse(self.decision(
            action="final_approve",
            capabilities=("approve_final",),
        ))

    def test_conflicting_verification_history(self):
        self.assertFalse(self.decision(
            action="final_approve",
            actor_id="LAB-001",
            capabilities=("approve_final",),
            technical_verifiers=("ANA-001",),
        ))

    def test_publish_approved(self):
        self.assertTrue(self.decision(
            action="publish",
            capabilities=("publish_coa",),
            approval_valid=True,
        ))

    def test_publish_without_approval(self):
        self.assertFalse(self.decision(
            action="publish",
            capabilities=("publish_coa",),
        ))

    def test_publish_invalid_approval(self):
        self.assertFalse(self.decision(
            action="publish",
            capabilities=("publish_coa",),
            approval_valid="True",
        ))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestAccessPolicy
    )

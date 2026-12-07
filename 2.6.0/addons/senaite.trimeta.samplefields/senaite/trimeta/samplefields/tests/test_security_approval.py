# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.approval import (
    create_approval,
    approval_is_valid,
    valid_snapshot,
)

SNAPSHOT = ("SAMPLE-001", 1, "a" * 64)


class TestSecurityApproval(unittest.TestCase):

    def setUp(self):
        self.facts = {
            "actor_id": "LAB-001",
            "capabilities": ("approve_final",),
            "authenticated": True,
            "native_allowed": True,
            "scope_allowed": True,
            "state_allowed": True,
            "contributors": ("ANA-001",),
            "technical_verifiers": ("TECH-001",),
        }

        self.approval = create_approval(
            SNAPSHOT, **self.facts
        )

    def check(self, **changes):
        arguments = {
            "approval": self.approval,
            "snapshot": SNAPSHOT,
            "state": "verified",
            "contributors": ("ANA-001",),
            "technical_verifiers": ("TECH-001",),
        }

        arguments.update(changes)

        return approval_is_valid(**arguments)

    def test_valid_approval(self):
        self.assertIs(self.check(), True)

    def test_published_approval(self):
        self.assertTrue(self.check(state="published"))

    def test_missing_approval(self):
        self.assertFalse(self.check(approval=None))

    def test_different_sample(self):
        self.assertFalse(self.check(
            snapshot=("SAMPLE-002", 1, "a" * 64)
        ))

    def test_modified_results(self):
        self.assertFalse(self.check(
            snapshot=("SAMPLE-001", 2, "b" * 64)
        ))

    def test_modified_fingerprint(self):
        self.assertFalse(self.check(
            snapshot=("SAMPLE-001", 1, "b" * 64)
        ))

    def test_reverted_results_require_new_approval(self):
        self.assertFalse(self.check(
            snapshot=("SAMPLE-001", 3, "a" * 64)
        ))

    def test_invalid_workflow_state(self):
        for state in (
                "assigned", "sample_received",
                "to_be_verified", "cancelled"):
            self.assertFalse(self.check(state=state))

    def test_changed_contributors(self):
        self.assertFalse(self.check(
            contributors=("ANA-001", "ANA-002")
        ))

    def test_changed_verifiers(self):
        self.assertFalse(self.check(
            technical_verifiers=("TECH-002",)
        ))

    def test_self_approval_denied(self):
        self.facts["actor_id"] = "ANA-001"
        self.assertIsNone(
            create_approval(SNAPSHOT, **self.facts)
        )

    def test_technical_verifier_cannot_approve(self):
        self.facts["actor_id"] = "TECH-001"
        self.assertIsNone(
            create_approval(SNAPSHOT, **self.facts)
        )

    def test_missing_permission(self):
        self.facts["capabilities"] = ()
        self.assertIsNone(
            create_approval(SNAPSHOT, **self.facts)
        )

    def test_invalid_revision_number(self):
        for revision in (0, -1, True, "1", None):
            self.assertFalse(valid_snapshot(
                ("SAMPLE-001", revision, "a" * 64)
            ))

    def test_corrupted_approval(self):
        self.approval["actor_id"] = "ANA-001"
        self.assertFalse(self.check())


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityApproval
    )

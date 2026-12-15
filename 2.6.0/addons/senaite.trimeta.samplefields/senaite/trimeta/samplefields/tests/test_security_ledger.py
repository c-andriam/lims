# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    read_ledger,
    advance_revision,
    current_approval,
    approve,
)


class Context(object):
    pass


class TestSecurityLedger(unittest.TestCase):

    def setUp(self):
        self.context = Context()

        self.snapshot = initialize(
            self.context,
            "SAMPLE-001",
            "a" * 64,
            "ANA-001",
        )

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

    def change(self, fingerprint=None, reason="data_change"):
        return advance_revision(
            self.context,
            self.snapshot,
            fingerprint or "b" * 64,
            "ANA-002",
            reason,
        )

    def test_initial_revision(self):
        self.assertEqual(
            self.snapshot,
            ("SAMPLE-001", 1, "a" * 64),
        )

    def test_invalid_initial_snapshot(self):
        with self.assertRaises(ValueError):
            initialize(
                Context(), "SAMPLE-001",
                "invalid", "ANA-001"
            )

    def test_duplicate_initialization_denied(self):
        with self.assertRaises(ValueError):
            initialize(
                self.context, "SAMPLE-001",
                "a" * 64, "ANA-001"
            )

    def test_revision_increment(self):
        snapshot = self.change()

        self.assertEqual(
            snapshot,
            ("SAMPLE-001", 2, "b" * 64),
        )

        self.assertEqual(
            len(read_ledger(self.context)["revisions"]),
            2,
        )

    def test_revision_history_links_are_not_reconstructed(self):
        from senaite.trimeta.samplefields.security.provenance import contributors_from_ledger
        old = read_ledger(self.context)["revisions"][0]
        changes = (("A-1", ("result", "stored_result")),)
        advance_revision(self.context, self.snapshot, "b" * 64,
                         "ANA-002", changes=changes)
        record = read_ledger(self.context)
        initial, event = record["revisions"]
        self.assertEqual(initial, old)
        self.assertNotIn("previous_snapshot", initial)
        self.assertEqual(event["changes"], changes)
        self.assertEqual(event["previous_snapshot"], self.snapshot)
        self.assertTrue(contributors_from_ledger(record, "SAMPLE-001"))
        event["previous_snapshot"] = ("SAMPLE-001", 1, "c" * 64)
        self.assertIsNone(contributors_from_ledger(record, "SAMPLE-001"))

    def test_refuse_inconsistent_replacement_evidence(self):
        with self.assertRaises(ValueError):
            advance_revision(self.context, self.snapshot, "c" * 64,
                             "ANA-002", replacement=("retest", "A1", "A1"))
        self.assertEqual(read_ledger(self.context)["snapshot"], self.snapshot)

    def test_stale_revision_denied(self):
        self.change()

        with self.assertRaises(ValueError):
            self.change("c" * 64)

    def test_unchanged_data_denied(self):
        with self.assertRaises(ValueError):
            self.change("a" * 64)

    def test_approval_persistence(self):
        approval = approve(
            self.context,
            self.snapshot,
            **self.facts
        )

        self.assertEqual(
            current_approval(self.context),
            approval,
        )

        self.assertTrue(
            approval["timestamp"].endswith("Z")
        )

    def test_denied_approval_leaves_no_record(self):
        self.facts["capabilities"] = ()

        with self.assertRaises(ValueError):
            approve(
                self.context,
                self.snapshot,
                **self.facts
            )

        self.assertIsNone(
            current_approval(self.context)
        )

    def test_duplicate_approval_denied(self):
        approve(
            self.context,
            self.snapshot,
            **self.facts
        )

        with self.assertRaises(ValueError):
            approve(
                self.context,
                self.snapshot,
                **self.facts
            )

    def test_modification_invalidates_approval(self):
        approve(
            self.context,
            self.snapshot,
            **self.facts
        )

        self.change()

        self.assertIsNone(
            current_approval(self.context)
        )

        self.assertEqual(
            len(read_ledger(self.context)["approvals"]),
            1,
        )

    def test_workflow_reset_invalidates_approval(self):
        approve(
            self.context,
            self.snapshot,
            **self.facts
        )

        snapshot = self.change(
            "a" * 64, "workflow_reset"
        )

        self.assertEqual(snapshot[1], 2)

        self.assertIsNone(
            current_approval(self.context)
        )

    def test_reverted_data_cannot_restore_approval(self):
        approve(
            self.context,
            self.snapshot,
            **self.facts
        )

        self.snapshot = self.change()
        self.change("a" * 64)

        self.assertIsNone(
            current_approval(self.context)
        )

    def test_read_cannot_modify_stored_record(self):
        record = read_ledger(self.context)

        record["snapshot"] = (
            "SAMPLE-002", 9, "b" * 64
        )

        self.assertEqual(
            read_ledger(self.context)["snapshot"],
            self.snapshot,
        )


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityLedger
    )

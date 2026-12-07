# -*- coding: utf-8 -*-
"""Independent ZODB transaction tests."""

import unittest
import transaction

from persistent import Persistent
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from ZODB.POSException import ConflictError

from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    read_ledger,
    advance_revision,
    current_approval,
    approve,
)


class ScientificRecord(Persistent):
    pass


class TestLedgerZODB(unittest.TestCase):

    def setUp(self):
        self.db = DB(MappingStorage())

        self.tm1 = transaction.TransactionManager()
        self.tm2 = transaction.TransactionManager()

        self.conn1 = self.db.open(
            transaction_manager=self.tm1
        )

        self.sample = ScientificRecord()
        self.conn1.root()["sample"] = self.sample

        self.snapshot = initialize(
            self.sample, "SAMPLE-001",
            "a" * 64, "ANA-001"
        )

        self.tm1.commit()

        self.conn2 = self.db.open(
            transaction_manager=self.tm2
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

    def test_authorization_preserves_transaction_conflicts(self):
        from senaite.trimeta.samplefields.security.native import read_native_facts
        from senaite.trimeta.samplefields.security.scope import check_object_scope
        from senaite.trimeta.samplefields.security.publication import publication_approval_valid

        class ConflictingRead(object):
            def getUser(self):
                raise ConflictError()

            def _p_activate(self):
                raise ConflictError()

        obj = ConflictingRead()
        with self.assertRaises(ConflictError):
            read_native_facts(obj, obj, "technical_verify", "verify")
        with self.assertRaises(ConflictError):
            check_object_scope(obj, (obj,))
        with self.assertRaises(ConflictError):
            publication_approval_valid(obj, "verified", (), ())

    def test_changed_analysis_conflicts_with_sample_write(self):
        from senaite.trimeta.samplefields.security.resolver import protect_read
        analysis = ScientificRecord()
        analysis.result = "1"
        self.conn1.root()["analysis"] = analysis
        self.tm1.commit()
        self.tm2.abort()
        self.assertEqual(analysis.result, "1")
        protect_read(analysis)
        self.conn2.root()["analysis"].result = "2"
        self.tm2.commit()
        self.sample.decision = "approved"
        with self.assertRaises(ConflictError):
            self.tm1.commit()

    def tearDown(self):
        self.tm1.abort()
        self.tm2.abort()
        self.conn1.close()
        self.conn2.close()
        self.db.close()

    def change(self, obj, fingerprint="b"):
        return advance_revision(
            obj, self.snapshot,
            fingerprint * 64, "ANA-002"
        )

    def approve_record(self, obj):
        return approve(
            obj, self.snapshot, **self.facts
        )

    def test_committed_revision_persists(self):
        snapshot = self.change(self.sample)
        self.tm1.commit()
        self.conn2.sync()

        self.assertEqual(
            read_ledger(
                self.conn2.root()["sample"]
            )["snapshot"],
            snapshot
        )

    def test_revision_rollback(self):
        self.change(self.sample)
        self.tm1.abort()

        self.assertEqual(
            read_ledger(self.sample)["snapshot"],
            self.snapshot
        )

    def test_committed_approval_persists(self):
        approval = self.approve_record(self.sample)
        self.tm1.commit()
        self.conn2.sync()

        self.assertEqual(
            current_approval(
                self.conn2.root()["sample"]
            ),
            approval
        )

    def test_approval_rollback(self):
        self.approve_record(self.sample)
        self.tm1.abort()

        self.assertIsNone(
            current_approval(self.sample)
        )

    def test_concurrent_revisions_conflict(self):
        other = self.conn2.root()["sample"]

        winner = self.change(self.sample)
        self.change(other, "c")

        self.tm1.commit()

        with self.assertRaises(ConflictError):
            self.tm2.commit()

        self.tm2.abort()
        self.conn2.sync()

        self.assertEqual(
            read_ledger(other)["snapshot"],
            winner
        )

    def test_concurrent_approval_and_change_conflict(self):
        other = self.conn2.root()["sample"]

        self.change(self.sample)
        self.approve_record(other)

        self.tm1.commit()

        with self.assertRaises(ConflictError):
            self.tm2.commit()

        self.tm2.abort()
        self.conn2.sync()

        self.assertIsNone(
            current_approval(other)
        )

    def test_aborted_change_preserves_approval(self):
        approval = self.approve_record(self.sample)
        self.tm1.commit()

        self.change(self.sample)
        self.tm1.abort()

        self.assertEqual(
            current_approval(self.sample),
            approval
        )


    def test_ghost_ledger_read(self):
        self.sample._p_deactivate()

        self.assertIsNone(self.sample._p_changed)

        self.assertEqual(
            read_ledger(self.sample)["snapshot"],
            self.snapshot
        )

    def test_ghost_duplicate_initialization_denied(self):
        self.sample._p_deactivate()

        self.assertIsNone(self.sample._p_changed)

        with self.assertRaises(ValueError):
            initialize(
                self.sample,
                "SAMPLE-001",
                "b" * 64,
                "ANA-002"
            )

        self.assertEqual(
            read_ledger(self.sample)["snapshot"],
            self.snapshot
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

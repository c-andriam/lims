# -*- coding: utf-8 -*-

import unittest

from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    advance_revision,
    read_ledger,
)
from senaite.trimeta.samplefields.security.provenance import (
    contributors_from_ledger,
)


class ScientificRecord(object):
    pass


class TestScientificProvenance(unittest.TestCase):

    def setUp(self):
        self.uid = "SAMPLE-001"
        self.context = ScientificRecord()

        initial = initialize(
            self.context, self.uid, "a" * 64, "ANA-001"
        )

        advance_revision(
            self.context, initial, "b" * 64, "ANA-002"
        )

        self.record = read_ledger(self.context)

    def resolve(self):
        return contributors_from_ledger(
            self.record, self.uid
        )

    def test_valid_provenance(self):
        self.assertEqual(
            self.resolve(), ("ANA-001", "ANA-002")
        )

    def test_missing_ledger(self):
        self.record = None
        self.assertIsNone(self.resolve())

    def test_wrong_sample(self):
        self.uid = "SAMPLE-002"
        self.assertIsNone(self.resolve())

    def test_missing_revision(self):
        self.record["revisions"] = (
            self.record["revisions"][-1],
        )
        self.assertIsNone(self.resolve())

    def test_invalid_actor(self):
        self.record["revisions"][1]["actor_id"] = ""
        self.assertIsNone(self.resolve())

    def test_invalid_initialization(self):
        self.record["revisions"][0]["reason"] = "data_change"
        self.assertIsNone(self.resolve())

    def test_stale_history(self):
        self.record["snapshot"] = (
            self.uid, 3, "c" * 64
        )
        self.assertIsNone(self.resolve())

    def test_revision_without_change(self):
        snapshot = (self.uid, 2, "a" * 64)

        self.record["revisions"][1]["snapshot"] = snapshot
        self.record["snapshot"] = snapshot

        self.assertIsNone(self.resolve())

    def test_workflow_reset(self):
        advance_revision(
            self.context,
            self.record["snapshot"],
            "b" * 64,
            "TECH-001",
            reason="workflow_reset",
        )

        self.record = read_ledger(self.context)

        self.assertEqual(
            self.resolve(),
            ("ANA-001", "ANA-002", "TECH-001"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

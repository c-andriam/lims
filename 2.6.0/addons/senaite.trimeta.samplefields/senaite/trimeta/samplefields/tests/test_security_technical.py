# -*- coding: utf-8 -*-

import unittest

from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    advance_revision,
    read_ledger,
    record_technical_verification,
    current_technical_verifiers,
)


class ScientificRecord(object):
    pass


class TestTechnicalVerification(unittest.TestCase):

    def setUp(self):
        self.context = ScientificRecord()

        self.snapshot = initialize(
            self.context, "SAMPLE-001",
            "a" * 64, "ANA-001"
        )

        self.required = ("ANALYSIS-001", "ANALYSIS-002")
        self.required_counts = dict(
            (uid, 1) for uid in self.required
        )

    def verify(self, uid, actor="TECH-001"):
        return record_technical_verification(
            self.context, self.snapshot, uid, actor
        )

    def resolve(self):
        return current_technical_verifiers(
            self.context, self.required, self.required_counts
        )

    def test_missing_verification(self):
        self.assertIsNone(self.resolve())

    def test_partial_verification(self):
        self.verify("ANALYSIS-001")
        self.assertIsNone(self.resolve())

    def test_complete_verification(self):
        self.verify("ANALYSIS-001")
        self.verify("ANALYSIS-002", "TECH-002")

        self.assertEqual(
            self.resolve(), ("TECH-001", "TECH-002")
        )

    def test_self_verification(self):
        with self.assertRaises(ValueError):
            self.verify("ANALYSIS-001", "ANA-001")

    def test_invalid_actor(self):
        with self.assertRaises(ValueError):
            self.verify("ANALYSIS-001", "")

    def test_duplicate_verification(self):
        self.verify("ANALYSIS-001")

        with self.assertRaises(ValueError):
            self.verify("ANALYSIS-001")

    def test_unexpected_analysis(self):
        self.verify("ANALYSIS-001")
        self.verify("ANALYSIS-002")
        self.verify("ANALYSIS-003")

        self.assertIsNone(self.resolve())

    def test_obsolete_verification(self):
        self.verify("ANALYSIS-001")
        self.verify("ANALYSIS-002")

        advance_revision(
            self.context, self.snapshot,
            "b" * 64, "ANA-002"
        )

        self.assertIsNone(self.resolve())

        record = read_ledger(self.context)

        self.assertEqual(
            len(record["technical_verifications"]), 2
        )

    def test_stale_snapshot(self):
        advance_revision(
            self.context, self.snapshot,
            "b" * 64, "ANA-002"
        )

        with self.assertRaises(ValueError):
            self.verify("ANALYSIS-001")


    def test_multiple_required_verifications(self):
        self.required_counts["ANALYSIS-001"] = 2

        self.verify("ANALYSIS-001", "TECH-001")
        self.verify("ANALYSIS-002", "TECH-001")

        self.assertIsNone(self.resolve())

        self.verify("ANALYSIS-001", "TECH-002")

        self.assertEqual(
            self.resolve(), ("TECH-001", "TECH-002")
        )

    def test_missing_required_count(self):
        del self.required_counts["ANALYSIS-001"]
        self.assertIsNone(self.resolve())

    def test_invalid_required_count(self):
        for count in (0, -1, True, "2", 1.5, None):
            self.required_counts["ANALYSIS-001"] = count
            self.assertIsNone(self.resolve())

    def test_foreign_required_count(self):
        self.required_counts["ANALYSIS-003"] = 1
        self.assertIsNone(self.resolve())


if __name__ == "__main__":
    unittest.main(verbosity=2)

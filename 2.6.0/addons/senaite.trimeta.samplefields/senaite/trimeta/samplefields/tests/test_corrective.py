# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields import corrective
from senaite.trimeta.samplefields.inventory import Refused


class TestCorrective(unittest.TestCase):
    def setUp(self):
        self.payload = dict(title="Repair", responsible="QA", start="2026-12-17",
                            due="2026-12-19", progress="0", evidence="")
        self.parent = "AUD-00000001"

    def make(self, old=None, **changes):
        return corrective.transition(old, self.parent, dict(self.payload, **changes),
                                     "actor", "now", 2 if old else 1)

    def test_transition(self):
        row = self.make()
        updated = self.make(row, progress="100", evidence="Report")
        self.assertEqual(row["progress"], 0)
        self.assertEqual(updated["progress"], 100)
        self.assertEqual(row["id"], updated["id"])
        self.assertEqual(corrective.status(updated, "2026-12-20"), "declared_complete")
        self.assertEqual(corrective.status(row, "2026-12-20"), "overdue")
        self.assertEqual(corrective.status(row, "2026-12-19"), "planned")
        self.assertEqual(corrective.status(self.make(progress="25"), "2026-12-18"), "in_progress")
        with self.assertRaises(Refused):
            corrective.transition(row, "AUD-00000002", self.payload, "a", "now", 2)

    def test_validation(self):
        for changes in (dict(progress="101"), dict(progress="100"),
                        dict(progress="-1"), dict(due="2026-12-16"), dict(responsible="")):
            with self.assertRaises(Refused):
                self.make(**changes)

    def test_independent_effectiveness(self):
        row = self.make(progress="100", evidence="Report")
        with self.assertRaises(Refused):
            corrective.verify(row, "effective", "Proof", "actor", "now", 2)
        result = corrective.verify(row, "effective", "Proof", "other", "now", 2)
        self.assertEqual(corrective.status(result, "2026-12-20"), "effective")
        self.assertNotIn("verification", row)
        with self.assertRaises(Refused):
            corrective.verify(result, "effective", "Proof", "third", "now", 3)
        changed = corrective.transition(result, self.parent, dict(self.payload, progress="90"),
                                        "actor", "later", 3)
        self.assertNotIn("verification", changed)

    def test_gantt(self):
        row = self.make()
        bar = corrective.gantt(row, "2026-12-17", 10)
        self.assertEqual(bar["left"], 0)
        self.assertEqual(bar["width"], 30)
        bar = corrective.gantt(row, "2026-12-18", 1)
        self.assertEqual(bar["width"], 100)
        self.assertTrue(bar["clipped_left"] and bar["clipped_right"])
        self.assertIsNone(corrective.gantt(row, "2026-12-20", 10))
        self.assertEqual(corrective.gantt(self.make(due="2026-12-17"), "2026-12-17", 1)["width"], 100)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCorrective)

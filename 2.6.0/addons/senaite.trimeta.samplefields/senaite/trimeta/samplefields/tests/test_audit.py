# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields import audit
from senaite.trimeta.samplefields.inventory import Refused


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.data = dict(date="2026-12-17", auditor="A", audited="B",
                         observation="Line 1\nLine 2", finding="Gap",
                         recommendation="Check", next_date="2027-01-01")

    def test_roles(self):
        for role in ("LabManager", "Manager"):
            self.assertEqual(audit.access(["Authenticated", role], "a"), "manage")
        self.assertEqual(audit.access(["Authenticated", "Analyst"], "a"), "read")
        for roles in (["Authenticated"], ["Authenticated", "Client", "LabManager"],
                      ["Anonymous", "Manager"], ["Authenticated", "RegulatoryInspector"]):
            self.assertIsNone(audit.access(roles, "a"))

    def test_history(self):
        first = audit.transition(None, self.data, "a", "2026-12-17 10:00:00", 1)
        second = audit.transition(first, dict(self.data, finding="Corrected"),
                                  "b", "2026-12-17 11:00:00", 2)
        self.assertEqual(first["finding"], "Gap")
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["created_by"], "a")
        self.assertEqual(second["updated_by"], "b")
        entry = audit.event(first, second)
        self.assertEqual(entry["before"]["finding"], "Gap")
        self.assertEqual(entry["after"]["finding"], "Corrected")
        second["finding"] = "not in journal"
        self.assertEqual(entry["after"]["finding"], "Corrected")
        self.assertEqual(first["observation"], "Line 1\nLine 2")
        with self.assertRaises(Refused):
            audit.transition(first, self.data, "b", "now", 2)

    def test_close(self):
        row = audit.transition(None, self.data, "a", "now", 1)
        with self.assertRaises(Refused):
            audit.close(row, [], "Proof", "a", "now", 2)
        action = dict(id="ACT-00000001", audit_id=row["id"], revision=3, progress=100)
        with self.assertRaises(Refused):
            audit.close(row, [action], "Proof", "a", "now", 2)
        action["verification"] = dict(outcome="effective")
        closed = audit.close(row, [action], "Proof", "a", "now", 2)
        self.assertEqual(closed["closure"]["actions"], (("ACT-00000001", 3),))
        self.assertNotIn("closure", row)
        with self.assertRaises(Refused):
            audit.transition(closed, dict(self.data, finding="New"), "a", "now", 3)

    def test_validation(self):
        for change in (dict(date="2026-02-30"), dict(next_date="2026-12-16"),
                       dict(auditor=""), dict(observation="x"*4001),
                       dict(finding="a\x00b"), dict(actor="forged")):
            with self.assertRaises(Refused):
                audit.transition(None, dict(self.data, **change), "a", "now", 1)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestAudit)

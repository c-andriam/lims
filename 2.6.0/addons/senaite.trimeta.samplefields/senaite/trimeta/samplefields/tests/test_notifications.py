# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.notifications import quality_alerts, notification_key, prepare_digest


class TestNotifications(unittest.TestCase):
    def test_quality(self):
        a = dict(id="AUD-00000001", audited="QA", next_date="2026-12-20")
        closed = dict(id="AUD-00000002", audited="QA closed", next_date="", closure={"actor": "qa"})
        row = dict(id="ACT-00000001", audit_id=a["id"], title="Action", due="2026-12-16", progress=50)
        rows = [row, dict(row, id="ACT-00000002", progress=100),
                dict(row, id="ACT-00000003", progress=100, verification={"outcome": "effective"}),
                dict(row, id="ACT-00000004", progress=100, verification={"outcome": "ineffective"}),
                dict(row, id="ACT-00000005", audit_id=closed["id"]),
                dict(row, id="ACT-00000006", audit_id="AUD-00000099")]
        alerts = quality_alerts([a, closed], rows, "2026-12-17", 7)
        self.assertEqual(dict((r["reference"], r["state_code"]) for r in alerts),
                         {"AUD-00000001": "upcoming", "ACT-00000001": "overdue",
                          "ACT-00000002": "verification_pending", "ACT-00000004": "ineffective"})
        self.assertEqual(row["progress"], 50)

    def test_deduplication(self):
        row = dict(category="stock", reference="QA-1", state_code="low", date="", title="A")
        key = notification_key(row, "2026-12-17")
        self.assertEqual(len(key), 64)
        self.assertEqual(key, notification_key(dict(row, title="B"), "2026-12-17"))
        self.assertNotEqual(key, notification_key(row, "2026-12-18"))
        self.assertNotEqual(key, notification_key(dict(row, state_code="empty"), "2026-12-17"))
        result = prepare_digest([row, row, dict(row, state_code="empty")], "2026-12-17", [key])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["state_code"], "empty")
        self.assertNotIn("key", row)
        self.assertEqual(prepare_digest([row, row], "2026-12-17", [key]), [])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotifications)

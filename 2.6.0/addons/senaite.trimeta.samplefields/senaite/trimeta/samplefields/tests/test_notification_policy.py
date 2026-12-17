# -*- coding: utf-8 -*-
import datetime
import unittest
from senaite.trimeta.samplefields import notification_policy as policy
from senaite.trimeta.samplefields.inventory import Refused


class TestNotificationPolicy(unittest.TestCase):
    def setUp(self):
        self.utc = datetime.datetime(2026, 12, 17, 5, 0)
        self.config = dict(policy.defaults(), enabled=True,
                           categories=("stock", "audit"))
        self.stock = dict(category="stock", reference="QA-1", state_code="low",
                          date="", title="Private title")
        self.audit = dict(category="audit", reference="AUD-00000001",
                          state_code="due", date="2026-12-17")

    def test_default_disabled(self):
        self.assertIsNone(policy.slot(policy.defaults(), self.utc))
        self.assertEqual(policy.plan(policy.defaults(), self.utc,
                                     [self.stock], ("stock",)), [])

    def test_window(self):
        self.assertEqual(policy.slot(self.config, self.utc), "2026-12-17")
        self.assertEqual(policy.slot(self.config, self.utc+datetime.timedelta(minutes=14)),
                         "2026-12-17")
        self.assertIsNone(policy.slot(self.config, self.utc+datetime.timedelta(minutes=15)))
        self.assertIsNone(policy.slot(self.config, self.utc-datetime.timedelta(minutes=1)))
        self.assertIsNone(policy.slot(self.config, self.utc+datetime.timedelta(days=2)))
        midnight = dict(self.config, hour=0, weekdays=(0,1,2,3,4,5,6))
        self.assertEqual(policy.slot(midnight, datetime.datetime(2026,12,16,21,0)),
                         "2026-12-17")

    def test_next_slot(self):
        self.assertIsNone(policy.next_slot(policy.defaults(), self.utc))
        self.assertEqual(policy.next_slot(self.config, self.utc), self.utc)
        self.assertEqual(policy.next_slot(self.config, self.utc-datetime.timedelta(minutes=1)), self.utc)
        self.assertEqual(policy.next_slot(self.config, self.utc+datetime.timedelta(minutes=15)),
                         self.utc+datetime.timedelta(days=1))
        friday = self.utc+datetime.timedelta(days=1, minutes=15)
        self.assertEqual(policy.next_slot(self.config, friday),
                         self.utc+datetime.timedelta(days=4))
        sunday = dict(self.config, weekdays=(6,), hour=0)
        self.assertEqual(policy.next_slot(sunday, self.utc),
                         datetime.datetime(2026,12,19,21,0))

    def test_fail_closed(self):
        for change in (dict(mode="live"), dict(route="real"), dict(hour=True),
                       dict(window_minutes=0), dict(weekdays=(True,)),
                       dict(categories=("stock","stock")), dict(categories=()),
                       dict(hour=23, minute=59), dict(email="qa@example.invalid")):
            with self.assertRaises(Refused):
                policy.validate(dict(self.config, **change))

    def test_scope_dedup(self):
        rows = [self.stock, self.stock, self.audit]
        result = policy.plan(self.config, self.utc, rows, ("stock",))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["category"], "stock")
        self.assertNotIn("title", result[0])
        self.assertEqual(policy.plan(self.config, self.utc, rows, ("stock",),
                                     [result[0]["id"]]), [])
        self.assertEqual(len(policy.plan(self.config, self.utc, rows, ("stock","audit"))), 2)
        self.assertEqual(policy.plan(self.config, self.utc, rows, ()), [])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationPolicy)

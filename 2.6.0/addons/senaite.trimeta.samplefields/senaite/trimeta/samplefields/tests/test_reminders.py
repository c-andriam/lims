# -*- coding: utf-8 -*-
import datetime
from decimal import Decimal
import unittest
from senaite.trimeta.samplefields.reminders import (
    purchase_alert, certificate_status, planned_calibrations)


class TestReminders(unittest.TestCase):
    def test_purchase(self):
        row = dict(kind="supply", balance=Decimal("1"), minimum=Decimal("1"))
        self.assertEqual(purchase_alert(row), "low")
        self.assertEqual(purchase_alert(dict(row, balance=Decimal(0))), "empty")
        self.assertIsNone(purchase_alert(dict(row, balance=Decimal(2))))
        equipment = dict(row, kind="equipment", issued=Decimal(2), balance=Decimal(0))
        self.assertIsNone(purchase_alert(equipment))
        self.assertIsNone(purchase_alert(dict(equipment, instrument_uid="a"*32)))
        self.assertEqual(purchase_alert(dict(equipment, issued=Decimal(0))), "empty")

    def test_certificates(self):
        today = "2026-12-17"
        self.assertEqual(certificate_status([], today, 7), ("missing", ""))
        self.assertEqual(certificate_status([("2026-01-01","2026-12-16")], today, 7),
                         ("overdue","2026-12-16"))
        self.assertEqual(certificate_status([("2026-12-18","2027-01-01")], today, 7),
                         ("not_started","2026-12-18"))
        self.assertEqual(certificate_status([("2026-01-01","2026-12-17"),
                                            ("2026-01-01","2027-01-01"),
                                            ("2026-12-18","2027-12-01")], today, 7),
                         ("future","2027-01-01"))
        self.assertEqual(certificate_status([("2026-12-19","2026-12-18")], today, 7),
                         ("missing",""))

    def test_planned(self):
        self.assertEqual(planned_calibrations(
            ["2026-12-16","2026-12-17","2026-12-24","2026-12-24","2026-12-25",None],
            "2026-12-17", 7), ["2026-12-17","2026-12-24"])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestReminders)

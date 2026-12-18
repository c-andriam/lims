# -*- coding: utf-8 -*-
import datetime
from decimal import Decimal
import unittest
from senaite.trimeta.samplefields.reminders import (
    purchase_alert, certificate_status, planned_calibrations)


class TestReminders(unittest.TestCase):
    def test_explicit_verification_permission_and_deadline(self):
        from senaite.trimeta.samplefields.reminders import verification_alert
        from senaite.trimeta.samplefields.notifications import prepare_digest

        class Instrument(object):
            def getField(self, name):
                return self if name == "TrimetaNextVerification" else None

            def checkPermission(self, mode, obj):
                return mode == "view" and self.visible

            def get(self, obj):
                if not self.visible:
                    raise AssertionError("Hidden field accessed")
                return self if self.due else None

            def asdatetime(self):
                return self.due

        obj = Instrument()
        obj.visible = False
        today = datetime.date(2026, 12, 18)
        self.assertIsNone(verification_alert(obj, today, 7))
        obj.visible = True
        obj.due = None
        self.assertIsNone(verification_alert(obj, today, 7))
        for delta, state in ((-1, "overdue"), (0, "due"), (7, "upcoming"), (8, None)):
            obj.due = datetime.datetime(2026, 12, 18) + datetime.timedelta(days=delta)
            alert = verification_alert(obj, today, 7)
            if not state:
                self.assertIsNone(alert)
                continue
            self.assertEqual(alert["state_code"], state)
            self.assertEqual(alert["urgent"], delta <= 0)
            self.assertEqual(alert["date"], obj.due.date().isoformat())
            alert["reference"] = "instrument"
            self.assertEqual(len(prepare_digest([alert, alert], today)), 1)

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

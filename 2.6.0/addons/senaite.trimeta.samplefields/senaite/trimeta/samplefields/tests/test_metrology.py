# -*- coding: utf-8 -*-
import datetime
import unittest

from senaite.trimeta.samplefields.metrology import assess, deadline
from senaite.trimeta.samplefields.metrology_fields import (
    CalibrationMetrologyExtender, calibration_assessment)


class TestMetrology(unittest.TestCase):
    def test_explicit_inclusive_limits_and_exact_precision(self):
        self.assertEqual(assess("10", "9,5", "g", "9.5", "10.5"), "ok")
        self.assertEqual(assess("10", "10.5", "g", "9.5", "10.5"), "ok")
        self.assertEqual(assess("10", "10.50000000000000001", "g",
                                "9.5", "10.5"), "nok")
        self.assertEqual(assess("0", "-0.01", "g", "-0.01", "0.01"), "ok")

    def test_missing_and_invalid_never_ok(self):
        for values in [
                ("10", "10", "", "9", "11"),
                ("10", "10", "g", "", "11"),
                ("", "10", "g", "9", "11")]:
            self.assertEqual(assess(*values), "missing")
        self.assertEqual(assess("10", "", "g", "9", "11"), "pending")
        for values in [
                ("10", "NaN", "g", "9", "11"),
                ("10", "<10", "g", "9", "11"),
                ("10", "10", "g", "11", "9"),
                ("12", "10", "g", "9", "11")]:
            self.assertEqual(assess(*values), "invalid")

    def test_deadline_boundaries(self):
        today = datetime.date(2026, 12, 17)
        for due, state in [(None, "missing"), ("2026-12-16", "overdue"),
                           ("2026-12-17", "due"), ("2026-12-24", "upcoming"),
                           ("2026-12-25", "future")]:
            self.assertEqual(deadline(due, today, 7), state)
        self.assertEqual(deadline("2026-12-18", today, 0), "future")

    def test_deadline_invalid_inputs(self):
        for due in ("2026-02-30", "2026-1-01", "17/12/2026"):
            with self.assertRaises(ValueError):
                deadline(due, "2026-12-17", 7)
        for horizon in (-1, 3661, True, "7"):
            with self.assertRaises(ValueError):
                deadline("2026-12-18", "2026-12-17", horizon)

    def test_verification_date_is_optional_and_ordered_once(self):
        from senaite.trimeta.samplefields.metrology_fields import InstrumentVerificationExtender
        extender = InstrumentVerificationExtender(None)
        field, = extender.getFields()
        self.assertFalse(field.required)
        order = extender.getOrder({"Metrologie": ["Existing"]})
        self.assertEqual(extender.getOrder(order)["Metrologie"],
                         ["Existing", "TrimetaNextVerification"])

    def test_fields_optional_and_ordered(self):
        extender = CalibrationMetrologyExtender(None)
        fields = extender.getFields()
        self.assertEqual(len(fields), 5)
        self.assertTrue(all(not field.required for field in fields))
        native = ["ReportID"]
        result = extender.getOrder({"default": native})
        self.assertEqual(result["default"], native)
        self.assertEqual(result["Metrologie"], [field.getName() for field in fields])

    def test_read_only_calibration_assessment(self):
        class Field(object):
            def __init__(self, value):
                self.value = value
            def get(self, context):
                return self.value
        class Calibration(object):
            values = {"TrimetaTarget": "10", "TrimetaMeasured": "10,1",
                      "TrimetaMeasureUnit": "g", "TrimetaLowerLimit": "9",
                      "TrimetaUpperLimit": "11"}
            def getField(self, name):
                return Field(self.values[name]) if name in self.values else None
        item = Calibration()
        before = dict(item.values)
        self.assertEqual(calibration_assessment(item), "ok")
        self.assertEqual(item.values, before)
        del item.values["TrimetaLowerLimit"]
        self.assertEqual(calibration_assessment(item), "missing")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestMetrology)

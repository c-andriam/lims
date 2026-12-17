# -*- coding: utf-8 -*-
import datetime
import unittest
from senaite.trimeta.samplefields.qualitydata.chronology import error, sample_error


class TestExtractionChronology(unittest.TestCase):
    def test_optional(self):
        self.assertIsNone(error(None, None))
        self.assertIsNone(error(datetime.date(2026, 12, 17), None))
        self.assertIsNotNone(error(None, datetime.date(2026, 12, 17)))

    def test_civil_order(self):
        start = datetime.datetime(2026, 12, 17, 23, 59)
        self.assertIsNone(error(start, datetime.datetime(2026, 12, 17, 0, 0)))
        self.assertIsNone(error(start, datetime.date(2026, 12, 18)))
        self.assertIsNotNone(error(start, datetime.date(2026, 12, 16)))

    def test_native_widget_dates_are_strict(self):
        from senaite.trimeta.samplefields.qualitydata.chronology import submitted_values
        self.assertEqual(submitted_values({"ExtractionDate": "2026-12-15",
                                          "ExtractionEndDate": ""}),
                         {"ExtractionDate": datetime.date(2026, 12, 15),
                          "ExtractionEndDate": None})
        for raw in ("2026-2-1", "2026-02-30", "2026-12-15T12:00", ["2026-12-15"], None):
            with self.assertRaises(ValueError):
                submitted_values({"ExtractionEndDate": raw})

    def test_combined_values(self):
        class Sample(object):
            def getField(self, name):
                return self

            def get(self, sample):
                return None
        sample = Sample()
        self.assertIsNone(sample_error(sample, dict(
            ExtractionDate=datetime.date(2026, 12, 17),
            ExtractionEndDate=datetime.date(2026, 12, 18))))
        self.assertIsNotNone(sample_error(sample, dict(
            ExtractionEndDate=datetime.date(2026, 12, 18))))


class TestSolventDates(unittest.TestCase):
    def test_each_solvent(self):
        from senaite.trimeta.samplefields.qualitydata.chronology import (
            validation_errors, SOLVENT_PREFIXES)

        class Sample(object):
            def getField(self, name):
                return self

            def get(self, sample):
                return None

        sample = Sample()
        start = datetime.date(2026, 1, 1)
        end = datetime.date(2026, 12, 31)
        for prefix in SOLVENT_PREFIXES:
            lot, made, expiry = [prefix + suffix for suffix in
                                 ("Lot", "ManufactureDate", "ExpiryDate")]
            self.assertEqual(validation_errors(sample, {}, names=(lot,)), {})
            self.assertIn(lot, validation_errors(sample, {made: start}, names=(made,)))
            self.assertIn(expiry, validation_errors(sample, {
                lot: "QA-LOT", made: end, expiry: start}, names=(expiry,)))
            self.assertEqual(validation_errors(sample, {
                lot: "QA-LOT", made: start, expiry: end}, names=(lot, made, expiry)), {})
            self.assertEqual(validation_errors(sample, {
                lot: "QA-LOT", expiry: end}, names=(lot, expiry)), {})


def test_suite():
    suite = unittest.TestSuite()
    for case in (TestExtractionChronology, TestSolventDates):
        suite.addTest(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    return suite

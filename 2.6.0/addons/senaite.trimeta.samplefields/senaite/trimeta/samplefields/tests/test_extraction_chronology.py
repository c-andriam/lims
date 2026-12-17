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


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestExtractionChronology)

# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.browser.sample_decimal import (
    SAMPLE_DECIMAL_FIELDS, display_decimal, normalize_sample_decimal)


class TestSampleDecimal(unittest.TestCase):
    def test_display_preserves_digits(self):
        for raw, expected in (
            ("450.50", "450,50"), ("4.00", "4,00"), ("90.00", "90,00"),
            ("45.00", "45,00"), ("0", "0,00"), ("-0.5", "-0,50"),
            ("0.001", "0,001"), ("12,50", "12,50")):
            self.assertEqual(display_decimal(raw), expected)

    def test_no_invented_values(self):
        for value in (None, "", "ND", "1,2.3", "<script>", "1e-3"):
            self.assertIsNone(display_decimal(value))

    def test_normalize_only_target_fields(self):
        for field in SAMPLE_DECIMAL_FIELDS:
            self.assertEqual(normalize_sample_decimal(field, "450,50"), "450.50")
            self.assertEqual(normalize_sample_decimal(field, "450.50"), "450.50")
            self.assertEqual(normalize_sample_decimal(field, "1,2.3"), "1,2.3")
        self.assertEqual(normalize_sample_decimal("Result", "1,10"), "1,10")
        marker = object()
        self.assertIs(normalize_sample_decimal("ReceptionWeight", marker), marker)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestSampleDecimal)

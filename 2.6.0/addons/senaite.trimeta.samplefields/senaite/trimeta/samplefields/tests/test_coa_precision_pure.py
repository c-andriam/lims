# -*- coding: utf-8 -*-
"""Tests independants du moteur PDF."""
import unittest
from senaite.trimeta.samplefields.coa.precision import format_coa_number


class TestCoaPrecisionPure(unittest.TestCase):

    def test_rounding_and_trailing_zeros(self):
        for raw, expected in (
            ("2.57777777778", "2,58"), ("0.5", "0,50"),
            ("28", "28,00"), ("0", "0,00"), ("-0.00", "0,00"),
            ("1.005", "1,01"), ("-1.005", "-1,01"),
            ("0.0266666666667", "0,03"), ("2,05", "2,05"),
        ):
            self.assertEqual(format_coa_number(raw, ","), expected)

    def test_qualifiers_and_small_results(self):
        for raw in ("<0,001", "ND", ""):
            self.assertEqual(format_coa_number(raw, ","), raw)
        for raw, expected in ((">=0,5", ">=0,50"), ("1,20e-5", "0,00"),
                              ("0,001", "0,00"), ("-0,001", "0,00")):
            self.assertEqual(format_coa_number(raw, ","), expected)

    def test_qualified_limits_keep_precision_in_both_languages(self):
        self.assertEqual(format_coa_number("<0.005", ","), "<0,005")
        self.assertEqual(format_coa_number(">0,005", "."), ">0.005")
        self.assertEqual(format_coa_number("<= 0.0010", ","), "<= 0,0010")
        self.assertEqual(format_coa_number(">=1,2e-5", "."), ">=1.2e-5")

    def test_decimal_point(self):
        self.assertEqual(format_coa_number("0.5"), "0.50")

    def test_long_value(self):
        self.assertEqual(format_coa_number("123456789012345678901234567890.125"),
                         "123456789012345678901234567890.13")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCoaPrecisionPure)

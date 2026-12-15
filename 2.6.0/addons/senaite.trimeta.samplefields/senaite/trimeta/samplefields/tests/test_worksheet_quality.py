# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.worksheet.quality import classify, evaluate


class TestQuality(unittest.TestCase):

    def test_limits_are_inclusive_and_exact(self):
        limits = {"min": "0", "max": "1,2"}
        for value in (0, "0.00", "1,2", "1.200"):
            self.assertEqual(classify(value, limits), "ok")
        for value in ("-0.01", "1.20000000000000001"):
            self.assertEqual(classify(value, limits), "nok")

    def test_incomplete_range_is_not_a_pass(self):
        for limits in ({}, {"min": 0}, {"max": 10},
                       {"min": "NaN", "max": 10}):
            self.assertEqual(classify(1, limits), "missing")
        self.assertEqual(classify(1, {"min": 3, "max": 0}), "invalid")

    def test_non_numeric_and_pending_are_distinct(self):
        limits = {"min": 0, "max": 1}
        self.assertEqual(classify("", limits), "pending")
        self.assertEqual(classify(1, limits, "<"), "indeterminate")
        self.assertEqual(classify("ND", limits), "indeterminate")

    def test_blank_duplicate_tolerance_is_not_zero(self):
        class Duplicate(object):
            portal_type = "DuplicateAnalysis"

            def getDuplicateVariation(self):
                return ""
        self.assertEqual(evaluate(Duplicate(), Duplicate()), "missing")

    def test_expired_reference(self):
        class Reference(object):
            portal_type = "ReferenceAnalysis"

            def isValid(self):
                return False
        self.assertEqual(evaluate(Reference(), Reference()), "expired")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestQuality)

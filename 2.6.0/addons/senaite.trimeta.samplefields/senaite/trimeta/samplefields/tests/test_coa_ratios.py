# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.coa.ratios import build_plan, validate_ratio


class Measurement(object):
    def __init__(self, keyword, result, unit="%"):
        self.getKeyword = lambda: keyword
        self.getResult = lambda: result
        self.getUnit = lambda: unit
        self.getResultType = lambda: "numeric"
        self.getDetectionLimitOperand = lambda: ""
        self.getResultOptions = lambda: ()
        self.getCalculation = lambda: None


class TestRatioGuards(unittest.TestCase):
    def setUp(self):
        self.mapping = dict(vanilline="VAN", phb="PHB", acide_vanillique="AV",
                            acide_phb="APHB", J32="R32", J33="R33", J34="R34",
                            J35="R35", J36="R36")
        self.n = Measurement("VAN", "2.58")
        self.d = Measurement("PHB", "0.05")
        self.r = Measurement("R32", "51.6", "")
        self.r.getDependencies = lambda: (self.d, self.n)
        self.r.getCalculation = lambda: self
        self._trimeta_ratio_keywords = self.mapping
        self.getMinifiedFormula = lambda: "[VAN]/[PHB]"

    def test_unregistered_analysis_untouched(self):
        validate_ratio(self.n)

    def test_five_formulas_and_dependency_order(self):
        for spec in build_plan(self.mapping):
            self.r.getKeyword = lambda: spec["keyword"]
            self.n.getKeyword = lambda: spec["numerator"]
            self.d.getKeyword = lambda: spec["denominator"]
            self.getMinifiedFormula = lambda: spec["formula"].replace(" ", "")
            validate_ratio(self.r)

    def test_no_substitution_or_censoring(self):
        for value in ("", None, "0", "0,0", "-1", "ND", "<0.1", "NaN", "Infinity"):
            self.d.getResult = lambda: value
            self.assertRaises(ValueError, validate_ratio, self.r)
        self.d.getResult = lambda: "0.05"
        self.n.getDetectionLimitOperand = lambda: "<"
        self.assertRaises(ValueError, validate_ratio, self.r)

    def test_wrong_positive_ratio_is_refused(self):
        self.r.getResult = lambda: "51.61"
        self.assertRaises(ValueError, validate_ratio, self.r)
        self.r.getResult = lambda: "6"
        self.assertRaises(ValueError, validate_ratio, self.r)

    def test_check_uses_unrounded_inputs_and_half_up_at_report_precision(self):
        self.n.getResult = lambda: "0,01005"
        self.d.getResult = lambda: "0.01"
        self.r.getResult = lambda: "1.005"
        validate_ratio(self.r)
        self.r.getResult = lambda: "1.004999"
        self.assertRaises(ValueError, validate_ratio, self.r)
        self.n.getResult = lambda: "1"
        self.d.getResult = lambda: "3"
        self.r.getResult = lambda: "0.333333333333"
        validate_ratio(self.r)

    def test_very_small_ratio_does_not_display_as_zero(self):
        from senaite.trimeta.samplefields.worksheet.export import worksheet_result
        self.n.getResult = lambda: "0.0000615"
        self.d.getResult = lambda: "0.05"
        self.r.getResult = lambda: "0.00123"
        validate_ratio(self.r)
        self.assertEqual(worksheet_result(self.r, "", ","), "0,00123")
        self.r.getResult = lambda: "0.004"
        self.assertRaises(ValueError, validate_ratio, self.r)

    def test_zero_numerator_only(self):
        self.n.getResult = lambda: "0"
        self.assertRaises(ValueError, validate_ratio, self.r)
        self.r.getResult = lambda: "0"
        validate_ratio(self.r)

    def test_unknown_or_mismatched_units(self):
        for unit in ("", "mg/kg", None):
            self.n.getUnit = lambda: unit
            self.assertRaises(ValueError, validate_ratio, self.r)
        self.n.getUnit = lambda: "%"
        self.r.getUnit = lambda: "%"
        self.assertRaises(ValueError, validate_ratio, self.r)

    def test_formula_and_dependencies_cannot_drift(self):
        self.getMinifiedFormula = lambda: "[PHB]/[VAN]"
        self.assertRaises(ValueError, validate_ratio, self.r)
        self.getMinifiedFormula = lambda: "[VAN]/[PHB]"
        self.r.getDependencies = lambda: (self.n, self.n)
        self.assertRaises(ValueError, validate_ratio, self.r)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestRatioGuards)

# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.snapshot import (
    SCIENTIFIC_ACCESSORS,
    collect_analysis,
    analysis_graph_fingerprint,
)


class Reference(object):

    def __init__(self, uid):
        self.uid = uid

    def UID(self):
        return self.uid


class ResultField(object):

    def get(self, context):
        return context.stored_result


class Calculation(Reference):

    def __init__(self, uid, formula):
        Reference.__init__(self, uid)
        self.formula = formula

    def getMinifiedFormula(self):
        return self.formula

    def getInterimFields(self):
        return []


class Analysis(Reference):

    def __init__(self, uid, result):
        Reference.__init__(self, uid)

        self.values = {
            accessor: ""
            for key, accessor in SCIENTIFIC_ACCESSORS
        }

        self.values.update({
            "getResult": result,
            "getUnit": "mg/kg",
            "getInterimFields": [],
            "getResultOptions": [],
            "getHidden": False,
        })

        self.stored_result = result
        self.dependencies = []
        self.method = Reference("METHOD-001")
        self.instrument = Reference("INST-001")
        self.calculation = None
        self.required_verifications = 1

    def __getattr__(self, name):
        if name not in self.values:
            raise AttributeError(name)

        return lambda: self.values[name]

    def getField(self, name):
        if name != "Result":
            raise ValueError(name)

        return ResultField()

    def getNumberOfRequiredVerifications(self):
        return self.required_verifications

    def getDependencies(self):
        return self.dependencies

    def getMethod(self):
        return self.method

    def getInstrument(self):
        return self.instrument

    def getCalculation(self):
        return self.calculation


class TestScientificSnapshot(unittest.TestCase):

    def setUp(self):
        self.a = Analysis("ANA-001", "0.0266666666667")
        self.b = Analysis("ANA-002", "5.00")

        self.b.dependencies = [self.a]

    def fingerprint(self):
        return analysis_graph_fingerprint(
            [self.a, self.b]
        )

    def test_raw_result_preserved(self):
        data = collect_analysis(self.a)

        self.assertEqual(
            data["result"], "0.0266666666667"
        )

    def test_analysis_order_independent(self):
        self.assertEqual(
            self.fingerprint(),
            analysis_graph_fingerprint(
                [self.b, self.a]
            ),
        )

    def test_dependency_result_change(self):
        before = self.fingerprint()

        self.a.values["getResult"] = "0.0266666666668"

        self.assertNotEqual(before, self.fingerprint())

    def test_report_specification_change(self):
        self.a.values["getResultsRange"] = {"max": "10", "rangecomment": "v1"}
        before = self.fingerprint()
        self.a.values["getResultsRange"]["rangecomment"] = "v2"
        self.assertNotEqual(before, self.fingerprint())

    def test_stored_result_change(self):
        before = self.fingerprint()

        self.a.stored_result = "0.0266666666668"

        self.assertNotEqual(before, self.fingerprint())

    def test_interim_change(self):
        before = self.fingerprint()

        self.a.values["getInterimFields"] = [
            {"keyword": "R1", "value": "0.025"}
        ]

        self.assertNotEqual(before, self.fingerprint())

    def test_method_change(self):
        before = self.fingerprint()

        self.a.method = Reference("METHOD-002")

        self.assertNotEqual(before, self.fingerprint())

    def test_formula_change(self):
        self.b.calculation = Calculation(
            "CALC-001", "[R1]*2"
        )

        before = self.fingerprint()

        self.b.calculation.formula = "[R1]*3"

        self.assertNotEqual(before, self.fingerprint())

    def test_detection_operand_change(self):
        before = self.fingerprint()

        self.a.values["getDetectionLimitOperand"] = "<"

        self.assertNotEqual(before, self.fingerprint())

    def test_missing_dependency_denied(self):
        with self.assertRaises(ValueError):
            analysis_graph_fingerprint([self.b])

    def test_circular_dependency_denied(self):
        self.a.dependencies = [self.b]

        with self.assertRaises(ValueError):
            self.fingerprint()

    def test_duplicate_analysis_denied(self):
        with self.assertRaises(ValueError):
            analysis_graph_fingerprint(
                [self.a, self.a]
            )

    def test_unsupported_float_denied(self):
        self.a.values["getResult"] = 0.03

        with self.assertRaises(ValueError):
            self.fingerprint()


    def test_verification_requirement_change(self):
        before = self.fingerprint()

        self.a.required_verifications = 2

        self.assertNotEqual(before, self.fingerprint())

    def test_verification_requirement_preserved(self):
        self.a.required_verifications = 3

        data = collect_analysis(self.a)

        self.assertEqual(data["required_verifications"], 3)

    def test_invalid_verification_requirements(self):
        for count in (0, -1, True, None, "2", 1.5):
            self.a.required_verifications = count

            with self.assertRaises(ValueError):
                self.fingerprint()


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestScientificSnapshot
    )

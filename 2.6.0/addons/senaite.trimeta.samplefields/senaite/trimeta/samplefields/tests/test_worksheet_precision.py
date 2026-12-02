# -*- coding: utf-8 -*-
"""Precision de presentation commune, sans changement de donnees."""
import unittest
from senaite.trimeta.samplefields.result_precision import language_decimal_mark, format_interim_measure, MeasurePresentationMixin
from senaite.trimeta.samplefields.worksheet.export import stored_numeric_result, worksheet_result, present_calculated_result


class Analysis(object):
    def __init__(self, value, kind="numeric", operand=""):
        self.value, self.kind, self.operand = value, kind, operand

    def getResult(self):
        return self.value

    def getResultType(self):
        return self.kind

    def getDetectionLimitOperand(self):
        return self.operand


class TestWorksheetPrecision(unittest.TestCase):
    def test_display_rounds_without_changing_stored_values(self):
        for value, expected in (("27.9", "27.90"), ("0.61", "0.61"),
                                ("2.05", "2.05"), ("2.0500", "2.05"),
                                ("0", "0.00"), ("-0.003", "0.00"),
                                ("1.234567890123456789", "1.23")):
            analysis = Analysis(value)
            self.assertEqual(worksheet_result(analysis, "native"), expected)
            self.assertEqual(analysis.getResult(), value)

    def test_scientific_notation_is_not_converted_to_a_float(self):
        self.assertEqual(stored_numeric_result('1.200e-12'), '1.200e-12')

    def test_detection_limit_operand_is_preserved(self):
        self.assertEqual(worksheet_result(Analysis('0.61', operand='<'), '1'), '<0.61')
        self.assertEqual(stored_numeric_result('> 2.050', '>'), '>2.050')
        self.assertEqual(stored_numeric_result('<=0.01'), '<=0.01')

    def test_client_decimal_mark_is_respected(self):
        self.assertEqual(stored_numeric_result('0.610', decimalmark=','), '0,610')
        self.assertEqual(stored_numeric_result('0,610'), '0.610')

    def test_empty_text_and_nonfinite_values_keep_native_format(self):
        for value in ('', None, 'NA', 'ND', 'NaN', 'inf', '1,234.5'):
            self.assertEqual(worksheet_result(Analysis(value), 'native'), 'native')

    def test_select_and_text_results_keep_native_labels(self):
        for kind in ('select', 'multiselect', 'string'):
            self.assertEqual(worksheet_result(Analysis('1', kind), 'Conforme'), 'Conforme')

    def test_result_is_never_written(self):
        analysis = Analysis('2.0500')
        worksheet_result(analysis, '2')
        self.assertEqual(analysis.getResult(), '2.0500')

    def test_numeric_choice_codes_keep_their_native_label(self):
        analysis = Analysis('1')
        analysis.getResultOptions = lambda: [{'ResultValue': '1', 'ResultText': 'Conforme'}]
        self.assertEqual(worksheet_result(analysis, 'Conforme'), 'Conforme')


    def test_calculated_readonly_input_uses_formatted_result(self):
        row = {"calculation": "uid", "allow_edit": ["Result"],
               "result_type": "numeric", "Result": "0.0266666666667",
               "formatted_result": "0.03"}
        row["allow_edit"].append("Remarks")
        rendered = present_calculated_result(dict(row))
        self.assertEqual(rendered["Result"], "0.0266666666667")
        self.assertEqual(rendered["formatted_result"], "0.03")
        self.assertEqual(rendered["allow_edit"], ["Remarks"])
        self.assertEqual(row["allow_edit"], ["Result", "Remarks"])
        self.assertEqual(present_calculated_result(rendered), rendered)
        for change in ({"calculation": ""}, {"allow_edit": []},
                       {"choices": {"Result": ["choice"]}},
                       {"Result": ""}, {"result_type": "string"},
                       {"formatted_result": ""}):
            item = dict(row, **change)
            self.assertEqual(present_calculated_result(dict(item)), item)


    def test_language_decimal_mark_overrides_only_supported_languages(self):
        for language, expected in (("fr", ","), ("fr-FR", ","),
                                   ("en", "."), ("en_US", ".")):
            self.assertEqual(language_decimal_mark(language, ";"), expected)
        self.assertEqual(language_decimal_mark("mg", "."), ".")

    def test_repetition_display_does_not_mutate_raw_values(self):
        for raw, expected in (("1.0", "1,00"), ("1.2", "1,20"),
                              ("0.0266666666667", "0,03"), ("0", "0,00"),
                              ("-1.005", "-1,01")):
            interim = {"keyword": "R1", "value": raw, "result_type": ""}
            before = dict(interim)
            self.assertEqual(format_interim_measure(interim, "native", ","), expected)
            self.assertEqual(interim, before)
        for change in ({"choices": "1|yes"}, {"result_type": "select"},
                       {"keyword": "Other"}, {"value": ""},
                       {"value": "ND"}, {"value": "NaN"}):
            interim = dict({"keyword": "R1", "value": "1.2"}, **change)
            self.assertEqual(format_interim_measure(interim, "native", ","), "native")

    def test_native_interim_hook_formats_presentation_only(self):
        class Native(object):
            def get_formatted_interim(self, interim):
                return "native"
        class View(MeasurePresentationMixin, Native):
            dmk = ","
        interim = {"keyword": "R2", "value": "1.234"}
        self.assertEqual(View().get_formatted_interim(interim), "1,23")
        self.assertEqual(interim["value"], "1.234")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestWorksheetPrecision)

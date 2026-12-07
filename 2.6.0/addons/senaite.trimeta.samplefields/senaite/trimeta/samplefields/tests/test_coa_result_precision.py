# -*- coding: utf-8 -*-
"""Resultats COA a deux decimales, cas particuliers et repli natif."""
import unittest
from senaite.trimeta.samplefields.coa.reportview import CoaValidationMixin
from senaite.trimeta.samplefields.tests.test_worksheet_precision import Analysis


class Model(object):
    decimal_mark = ','

    def get_formatted_result(self, analysis):
        return 'NATIVE'


class Wrapper(object):
    def __init__(self, value, kind='numeric', operand=''):
        self.instance = Analysis(value,kind,operand)


class TestCoaResultPrecision(unittest.TestCase):
    def test_ordinary_results_have_two_decimal_places(self):
        view = CoaValidationMixin()
        for value, expected in [('27.9','27,90'),('0.61','0,61'),('2.0500','2,05'),('0','0,00'),('2.57777777778','2,58'),('1.005','1,01'),('0.0266666666667','0,03'),('0.001','0,00'),('-0.00','0,00')]:
            self.assertEqual(view.get_coa_result(Model(),Wrapper(value)),expected)

    def test_decimal_mean_is_rendered_in_each_report_language(self):
        from senaite.trimeta.samplefields.repetitions import average_interims
        mean = average_interims([{"keyword": "R1", "value": "0,08"},
                                 {"keyword": "R2", "value": "0,09"}])
        view = CoaValidationMixin()
        for language, expected in (("fr", "0,09"), ("en", "0.09")):
            view._coa_language = language
            self.assertEqual(view.get_coa_result(Model(), Wrapper(str(mean))), expected)

    def test_detection_limit_is_preserved_and_escaped_for_html(self):
        self.assertEqual(CoaValidationMixin().get_coa_result(Model(),Wrapper('0.61',operand='<')),'&lt;0,61')

    def test_scientific_measure_is_rounded(self):
        self.assertEqual(CoaValidationMixin().get_coa_result(Model(),Wrapper('1.20e-5')),'0,00')

    def test_text_choices_and_absent_results_keep_native_formatting(self):
        view = CoaValidationMixin()
        for value, kind in [('1','select'),('NA','numeric'),('','numeric')]:
            self.assertEqual(view.get_coa_result(Model(),Wrapper(value,kind)),'NATIVE')
        wrapper = Wrapper('1')
        wrapper.instance.getResultOptions = lambda: [{'ResultValue':'1','ResultText':'Conforme'}]
        self.assertEqual(view.get_coa_result(Model(),wrapper),'NATIVE')


    def test_pending_provisional_measure_is_not_a_zero(self):
        model = Model()
        model.is_provisional = lambda: True
        view = CoaValidationMixin()
        self.assertEqual(view.get_coa_result(model, Wrapper('')), 'En attente')
        self.assertEqual(view.get_coa_result(model, Wrapper('0')), '0,00')


    def test_language_specific_numbers_and_pending_values(self):
        model = Model()
        model.is_provisional = lambda: True
        view = CoaValidationMixin()
        view._coa_language = 'en'
        self.assertEqual(view.get_coa_result(model, Wrapper('2.57777777778')), '2.58')
        self.assertEqual(view.get_coa_result(model, Wrapper('0.61', operand='<')), '&lt;0.61')
        self.assertEqual(view.get_coa_result(model, Wrapper('')), 'Pending')
        view._coa_language = 'fr'
        self.assertEqual(view.get_coa_result(model, Wrapper('2.57777777778')), '2,58')

    def test_language_is_restored_even_when_rendering_fails(self):
        original = object()
        view = CoaValidationMixin()
        view.request = original

        def render(context, **options):
            self.assertEqual(view.request.getPreferredLanguages(), ['en'])
            self.assertEqual(view._coa_language, 'en')
            raise RuntimeError('render error')

        view.COA_BODY_TEMPLATE = render
        with self.assertRaises(RuntimeError):
            view.render_trimeta_coa(None, 'en')
        self.assertIs(view.request, original)
        self.assertIsNone(view._coa_language)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCoaResultPrecision)

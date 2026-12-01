# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.coa.language import coa_term, coa_decimal_mark, coa_date


class TestCoaLanguage(unittest.TestCase):
    def test_professional_terms(self):
        for fr, en in (
            (u"Vanilline", u"Vanillin"),
            (u"Gluco-vanilline", u"Glucovanillin"),
            (u"Acide vanillique", u"Vanillic acid"),
            (u"PHB", u"PHB"),
            (u"Acide PHB", u"PHB acid"),
            (u"Taux d'humidité", u"Moisture content"),
            (u"Activité de l'eau", u"Water activity"),
            (u"Vanille noire", u"Black vanilla"),
            (u"Informations du laboratoire", u"Laboratory Information"),
            (u"Analyses physico-chimiques", u"Physicochemical analyses"),
        ):
            self.assertEqual(coa_term(fr, "en"), en)
            self.assertEqual(coa_term(en, "fr"), fr)

    def test_unmapped_values_are_not_modified(self):
        for value in (u"Alain RASOA", u"LOT-TEST-001", u"ND", u"Autre texte", u""):
            for language in ("en", "fr"):
                self.assertEqual(coa_term(value, language), value)

    def test_marks_and_date_format(self):
        self.assertEqual(coa_decimal_mark("en", ","), ".")
        self.assertEqual(coa_decimal_mark("fr", "."), ",")
        self.assertEqual(coa_decimal_mark(None, ","), ",")
        self.assertEqual(coa_date("01/12/2026 16:52", "en"), "2026-12-01 16:52")
        self.assertEqual(coa_date("01/12/2026 16:52", "fr"), "01/12/2026 16:52")
        self.assertEqual(coa_date("", "en"), "")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCoaLanguage)

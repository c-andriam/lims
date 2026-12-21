# -*- coding: utf-8 -*-
"""C11: resolution des vues sur un vrai site SENAITE."""
import unittest
from bika.lims import api
from zope.interface import alsoProvides
from senaite.trimeta.samplefields.browser.multi_results import TrimetaMultiResults
from senaite.trimeta.samplefields.browser.sample_results import (
    TrimetaLabAnalysesTable, TrimetaFieldAnalysesTable, TrimetaQCAnalysesTable)
from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.tests.base import TrimetaTestCase
from senaite.trimeta.samplefields.tests.utils import SampleFactory


class TestSampleResultPrecisionWiring(TrimetaTestCase):
    def test_multi_results_view(self):
        alsoProvides(self.request, ISenaiteTrimetaLayer)
        view = api.get_view("multi_results", context=self.portal.samples, request=self.request)
        self.assertIsInstance(view, TrimetaMultiResults)
        from senaite.trimeta.samplefields.browser.multi_results import TrimetaMultiResultsClassic
        classic = api.get_view("multi_results_classic", context=self.portal.samples, request=self.request)
        self.assertIsInstance(classic, TrimetaMultiResultsClassic)

    def test_sample_viewlet_resolves_trimeta_tables(self):
        sample = SampleFactory(self.portal, self.request).create()
        alsoProvides(self.request, ISenaiteTrimetaLayer)
        for name, expected in (
                ("table_lab_analyses", TrimetaLabAnalysesTable),
                ("table_field_analyses", TrimetaFieldAnalysesTable),
                ("table_qc_analyses", TrimetaQCAnalysesTable)):
            view = api.get_view(name, context=sample, request=self.request)
            self.assertIsInstance(view, expected, name)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSampleResultPrecisionWiring)

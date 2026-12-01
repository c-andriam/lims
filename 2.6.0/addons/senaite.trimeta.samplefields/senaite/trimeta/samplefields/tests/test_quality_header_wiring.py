# -*- coding: utf-8 -*-
import unittest

from zope.viewlet.interfaces import IViewlet
from Products.Five.browser import BrowserView
from senaite.core.browser.viewlets.interfaces import ISampleHeader
from senaite.core.interfaces import ISenaiteCore
from senaite.trimeta.samplefields.browser.sampleheader import TrimetaSampleHeaderViewlet
from senaite.trimeta.samplefields.interfaces import ISenaiteTrimetaLayer
from senaite.trimeta.samplefields.tests.base import TrimetaTestCase
from senaite.trimeta.samplefields.tests.utils import SampleFactory
from zope.component import getMultiAdapter
from zope.interface import alsoProvides


class TestQualityHeaderWiring(TrimetaTestCase):
    def test_native_header_is_specialized(self):
        sample = SampleFactory(self.portal, self.request).create()
        alsoProvides(self.request, ISenaiteCore)
        alsoProvides(self.request, ISenaiteTrimetaLayer)
        view = BrowserView(sample, self.request)
        manager = getMultiAdapter((sample, self.request, view), ISampleHeader,
                                  name="senaite.sampleheader")
        header = getMultiAdapter((sample, self.request, view, manager), IViewlet,
                                 name="senaite.core.sampleheader")
        self.assertIsInstance(header, TrimetaSampleHeaderViewlet)
        config = header.get_configuration()
        self.assertIn("quality_sections", config)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestQualityHeaderWiring)

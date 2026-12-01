# -*- coding: utf-8 -*-
"""C06: tests du vrai catalogue natif et du chemin de recherche listing."""
import unittest
from bika.lims.interfaces import IListingSearchableTextProvider
from senaite.core.api import catalog as capi
from senaite.core.catalog import SAMPLE_CATALOG
from senaite.trimeta.samplefields.tests.base import TrimetaTestCase
from senaite.trimeta.samplefields.tests.utils import SampleFactory
from senaite.trimeta.samplefields.setuphandlers import reindex_sample_search
from zope.component import getMultiAdapter


class TestSampleSearchIntegration(TrimetaTestCase):
    def setUp(self):
        super(TestSampleSearchIntegration, self).setUp()
        self.factory = SampleFactory(self.portal, self.request)
        self.catalog = capi.get_catalog(SAMPLE_CATALOG)
        self.first = self.factory.create(SampleCode="TEST-REC-004",
                                         ClientSampleID="LOT-TEST-004",
                                         Origin=u"Andapa")
        self.second = self.factory.create(SampleCode="TEST-REC-005",
                                          ClientSampleID="LOT-TEST-005",
                                          Origin=u"Région Sava")
        for sample in (self.first, self.second):
            sample.reindexObject()

    def search(self, term, **filters):
        filters["listing_searchable_text"] = capi.to_searchable_text_qs(
            term).encode("utf-8")
        return set(brain.UID for brain in self.catalog(filters))

    def test_provider_is_registered_for_native_catalog(self):
        provider = getMultiAdapter((self.first, self.catalog),
                              IListingSearchableTextProvider,
                              name="trimeta_sample_search")
        self.assertIn(u"TEST-REC-004", provider())
        self.assertIn(u"Andapa", provider())

    def test_complete_code_prefix_and_case(self):
        self.assertEqual(self.search("TEST-REC-004"), {self.first.UID()})
        self.assertEqual(self.search("test-rec-004"), {self.first.UID()})
        self.assertEqual(self.search("TEST-REC"),
                         {self.first.UID(), self.second.UID()})

    def test_origin_and_existing_searches(self):
        self.assertEqual(self.search("Andapa"), {self.first.UID()})
        self.assertEqual(self.search(u"Region Sava"), {self.second.UID()})
        self.assertEqual(self.search("LOT-TEST-004"), {self.first.UID()})
        self.assertEqual(self.search(self.first.getId()), {self.first.UID()})

    def test_search_combines_with_existing_filters_and_no_match(self):
        self.assertEqual(self.search("TEST-REC", getClientSampleID="LOT-TEST-005"),
                         {self.second.UID()})
        self.assertEqual(self.search("TEST-REC-004", UID=self.second.UID()), set())
        self.assertEqual(self.search("nonexistent-search-token"), set())

    def test_index_follows_edits_and_upgrade_can_be_replayed(self):
        self.first.getField("SampleCode").set(self.first, "UPDATED-NEW-042")
        self.first.reindexObject()
        self.assertEqual(self.search("UPDATED-NEW-042"), {self.first.UID()})
        self.assertEqual(self.search("TEST-REC-004"), set())
        reindex_sample_search()
        reindex_sample_search()
        self.assertEqual(self.search("UPDATED-NEW-042"), {self.first.UID()})
        self.assertEqual(self.first.getField("SampleCode").get(self.first),
                         "UPDATED-NEW-042")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSampleSearchIntegration)

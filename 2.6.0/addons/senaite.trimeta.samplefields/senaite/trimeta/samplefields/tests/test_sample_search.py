# -*- coding: utf-8 -*-
"""Tests du fournisseur de texte C06, sans site Plone."""
import unittest
from senaite.trimeta.samplefields.sample_search import (
    search_terms, SampleSearchTextProvider)


class Field(object):
    def __init__(self, name):
        self.name = name

    def get(self, sample):
        return sample.values[self.name]


class Sample(object):
    def __init__(self, **values):
        self.values = values
        self.reads = []

    def getField(self, name):
        self.reads.append(name)
        return Field(name) if name in self.values else None


class TestSampleSearch(unittest.TestCase):
    def test_codes_keep_punctuation_and_case(self):
        self.assertEqual(search_terms([u" TEST-REC-004 ", u"VN-0001"]),
                         [u"TEST-REC-004", u"VN-0001"])

    def test_accent_variants(self):
        self.assertEqual(search_terms([u"Andr\u00e9", u"André", u"Andre"]),
                         [u"André", u"Andre"])

    def test_empty_and_duplicates(self):
        self.assertEqual(search_terms([None, "", "  ", "Sava", "Sava"]),
                         [u"Sava"])

    def test_utf8_and_unicode(self):
        self.assertEqual(search_terms([u"Région".encode("utf-8")]),
                         [u"Région", u"Region"])

    def test_provider_reads_only_whitelisted_fields(self):
        sample = Sample(SampleCode="TEST-REC-004", Origin=u"Andapa",
                        Comment="secret", FinalValidator="private")
        before = dict(sample.values)
        self.assertEqual(SampleSearchTextProvider(sample, object())(),
                         [u"TEST-REC-004", u"Andapa"])
        self.assertEqual(sample.reads, ["SampleCode", "Origin"])
        self.assertEqual(sample.values, before)

    def test_legacy_sample_without_fields(self):
        self.assertEqual(SampleSearchTextProvider(Sample(), object())(), [])

    def test_change_is_read_on_next_indexing(self):
        sample = Sample(SampleCode="BEFORE")
        provider = SampleSearchTextProvider(sample, object())
        self.assertEqual(provider(), [u"BEFORE"])
        sample.values["SampleCode"] = "AFTER"
        self.assertEqual(provider(), [u"AFTER"])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestSampleSearch)

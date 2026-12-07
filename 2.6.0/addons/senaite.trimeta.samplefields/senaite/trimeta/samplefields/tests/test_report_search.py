# -*- coding: utf-8 -*-
import os
import unittest
import xml.etree.ElementTree as ET
from senaite.trimeta.samplefields.report_search import (
    extend_report_search, reindex_primary_reports)


class Field(object):
    def get(self, sample):
        return sample.code


class Sample(object):
    def __init__(self, code=None, lot=None, uid="S1"):
        self.code, self.lot, self.uid = code, lot, uid
        self.reports = []
        self.reads = []

    def getField(self, name):
        self.reads.append(name)
        return Field() if self.code is not None else None

    def getClientSampleID(self):
        return self.lot

    def UID(self):
        return self.uid

    def getReports(self):
        return self.reports


class Report(object):
    def __init__(self, primary):
        self.primary = primary
        self.calls = []

    def getAnalysisRequest(self):
        return self.primary

    def reindexObject(self, **kwargs):
        self.calls.append(kwargs)


class TestReportSearch(unittest.TestCase):
    def test_native_terms_preserved_and_custom_fields_added(self):
        native = u"VR-0001 A4 portrait template.pt sample-other a@example.com"
        sample = Sample("TEST-REC-002", "LOT-TEST-002")
        self.assertEqual(extend_report_search(native, sample),
                         native + u" TEST-REC-002 LOT-TEST-002")
        self.assertEqual(sample.reads, ["SampleCode"])

    def test_legacy_missing_fields(self):
        self.assertEqual(extend_report_search("VR-0001", Sample()), u"VR-0001")
        self.assertEqual(extend_report_search("VR-0001", None), u"VR-0001")

    def test_unicode_and_duplicates(self):
        self.assertEqual(extend_report_search("", Sample(u"Région", u"Région")),
                         u"Région Region")

    def test_current_values(self):
        sample = Sample("BEFORE", "LOT-1")
        sample.code = "AFTER"
        sample.lot = "LOT-2"
        self.assertEqual(extend_report_search("VR-0001", sample),
                         u"VR-0001 AFTER LOT-2")

    def test_sample_change_only_reindexes_own_primary_reports(self):
        sample = Sample()
        first, second = Report(sample), Report(sample)
        foreign, missing = Report(Sample(uid="S2")), Report(None)
        sample.reports = [first, foreign, missing, second]
        reindex_primary_reports(sample)
        expected = [{"idxs": ["arreport_searchable_text"]}]
        self.assertEqual(first.calls, expected)
        self.assertEqual(second.calls, expected)
        self.assertEqual(foreign.calls, [])
        self.assertEqual(missing.calls, [])

    def test_wiring_and_profile_version(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        zcml = ET.parse(os.path.join(root, "configure.zcml")).getroot()
        ns = "{http://namespaces.zope.org/zope}"
        self.assertTrue(any(el.get("name") == "arreport_searchable_text"
                            and el.get("factory") == ".report_indexer.arreport_searchable_text"
                            for el in zcml.iter(ns + "adapter")))
        self.assertTrue(any(el.get("handler") == ".report_indexer.on_sample_modified"
                            for el in zcml.iter(ns + "subscriber")))
        meta = ET.parse(os.path.join(root, "profiles/default/metadata.xml"))
        self.assertGreaterEqual(int(meta.findtext("version")), 1015)
        upgrades = ET.parse(os.path.join(root, "upgrades/configure.zcml")).getroot()
        self.assertTrue(any(el.get("source") == "1014"
                            and el.get("destination") == "1015"
                            and el.get("handler") == ".v1015.upgrade"
                            for el in upgrades))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestReportSearch)

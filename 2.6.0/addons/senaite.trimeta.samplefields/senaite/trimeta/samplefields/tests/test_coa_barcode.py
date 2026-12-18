# -*- coding: utf-8 -*-
import unittest
import base64
import xml.etree.ElementTree as ET
from senaite.trimeta.samplefields.coa.barcode import PATTERNS, symbols, barcode_uri


class TestCode128(unittest.TestCase):
    def test_table(self):
        self.assertEqual(len(PATTERNS), 107)
        self.assertEqual(len(set(PATTERNS)), 107)
        self.assertTrue(all(sum(map(int, p)) == 11 for p in PATTERNS[:-1]))
        self.assertEqual(PATTERNS[106], "2331112")

    def test_checksum_and_bounds(self):
        self.assertEqual(symbols("AB"), (104, 33, 34, 102, 106))
        for value in ("", "A"*25, u"é", "A\nB"):
            self.assertEqual(symbols(value), ())
            self.assertEqual(barcode_uri(value), "")

    def test_image_geometry(self):
        data = barcode_uri("QAT-0001").split(",", 1)[1]
        root = ET.fromstring(base64.b64decode(data))
        self.assertEqual(root.attrib["viewBox"], "0 0 143 40")
        group = root.find("{http://www.w3.org/2000/svg}g")
        self.assertEqual(group[0].attrib["x"], "10")
        self.assertEqual(int(group[-1].attrib["x"]) + int(group[-1].attrib["width"]), 133)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCode128)

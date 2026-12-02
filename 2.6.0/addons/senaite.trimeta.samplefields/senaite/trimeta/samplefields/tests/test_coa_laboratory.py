# -*- coding: utf-8 -*-
import unittest
import io
import os
from senaite.trimeta.samplefields.coa.laboratory import (
    laboratory_identity, footer_lines, website_href, reproduction_notice)


class TestLaboratoryIdentity(unittest.TestCase):
    def test_empty_and_default_name(self):
        for name in (None, "", "  ", "Laboratory Information", "Laboratory"):
            data = laboratory_identity(name=name)
            self.assertEqual(data["name"], "")
            self.assertEqual(footer_lines(data, "Phone", "Fax"), [])

    def test_official_name_is_not_translated_or_replaced(self):
        data = laboratory_identity(name=u"  Laboratoire d’Analyses — TEST  ")
        self.assertEqual(data["name"], u"Laboratoire d’Analyses — TEST")
        self.assertEqual(footer_lines(data, "Phone", "Fax"), [data["name"]])

    def test_separate_addresses(self):
        postal = {"address": "Postal", "zip": "001", "city": "City"}
        physical = {"address": "Physical", "country": "Country"}
        data = laboratory_identity(postal=postal, physical=physical)
        self.assertEqual(data["header_address"], ["Postal", "001 City"])
        self.assertEqual(data["footer_address"], ["Physical", "Country"])
        self.assertEqual(postal["address"], "Postal")

    def test_partial_address_and_fallback(self):
        for args in ({"postal": {"city": "City"}}, {"physical": {"city": "City"}}):
            data = laboratory_identity(**args)
            self.assertEqual(data["header_address"], ["City"])
            self.assertEqual(data["footer_address"], ["City"])

    def test_phone_fax_and_missing_contacts(self):
        data = laboratory_identity(phone=" 123 ", fax=" ", email="lab@example.invalid")
        self.assertEqual(footer_lines(data, u"Téléphone", "Fax"),
                         [u"Téléphone : 123 • lab@example.invalid"])
        self.assertEqual(footer_lines(data, "Phone", "Fax"),
                         [u"Phone : 123 • lab@example.invalid"])

    def test_fax_only(self):
        self.assertEqual(footer_lines(laboratory_identity(fax="456"), "Phone", "Fax"),
                         ["Fax : 456"])

    def test_all_contact_combinations(self):
        import itertools
        for mask in itertools.product((False, True), repeat=4):
            data = laboratory_identity(**dict(
                (name, value if enabled else "")
                for (name, value), enabled in zip(
                    [("phone", "123"), ("fax", "456"), ("email", "lab@example.invalid"),
                     ("website", "https://example.invalid")], mask)))
            lines = footer_lines(data, "Phone", "Fax")
            self.assertEqual(len(lines), int(any(mask)))
            if lines:
                self.assertEqual(lines[0].count(u" • "), sum(mask) - 1)
                self.assertFalse(lines[0].startswith(u"•"))
                self.assertFalse(lines[0].endswith(u"•"))

    def test_website_links_only_for_http_https(self):
        self.assertEqual(website_href("https://example.invalid"), "https://example.invalid")
        for url in ("", "javascript:alert(1)", "file:///etc/passwd", "//example.invalid",
                    "https://user:secret@example.invalid", "https://", "https://bad host"):
            self.assertEqual(website_href(url), "")


    def test_reproduction_notice_official_name_or_neutral_fallback(self):
        for lang in ("fr", "en"):
            empty = reproduction_notice(laboratory_identity("Laboratory Information"), lang)
            self.assertNotIn("Laboratory Information", empty)
            self.assertNotIn(u"Informations du laboratoire", empty)
            official = u"Laboratoire d’Analyses — TEST"
            self.assertIn(official, reproduction_notice(laboratory_identity(official), lang))
        self.assertIn(u"partiellement", reproduction_notice(laboratory_identity(), "fr"))

    def test_coa_layout_and_identity_wiring(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        def read(name):
            with io.open(os.path.join(root, "coa", "templates", name),
                         encoding="utf-8") as source:
                return source.read()
        self.assertIn("view.coa_reproduction_notice()", read("coa_discreeter.pt"))
        self.assertNotIn("laboratory/title", read("coa_discreeter.pt"))
        results = read("results.pt")
        self.assertIn("width: 14%", results)
        self.assertIn("width: 37%", results)
        self.assertIn("white-space:nowrap;", results)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestLaboratoryIdentity)

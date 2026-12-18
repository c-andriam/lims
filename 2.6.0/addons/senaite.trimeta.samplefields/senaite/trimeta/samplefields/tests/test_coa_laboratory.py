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
        self.assertEqual(footer_lines(data, "Phone", "Fax"), [])

    def test_separate_addresses(self):
        postal = {"address": "Postal", "zip": "001", "city": "City"}
        physical = {"address": "Physical", "country": "Country"}
        data = laboratory_identity(postal=postal, physical=physical)
        self.assertEqual(data["header_address"], ["Physical", "Country"])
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

    def test_native_number_fallback_respects_visibility(self):
        from senaite.trimeta.samplefields.coa.laboratory import laboratory_number

        class Laboratory(object):
            def getPhone(self):
                return " 123 "

            def getField(self, name):
                return self if name == "BusinessFax" else None

            def checkPermission(self, mode, instance):
                return mode == "view" and self.visible

            def get(self, obj):
                if not self.visible:
                    raise AssertionError("Hidden field read")
                return "456"

        lab = Laboratory()
        lab.visible = False
        self.assertEqual(laboratory_number(lab, "Phone"), "123")
        self.assertEqual(laboratory_number(lab, "Fax"), "")
        lab.visible = True
        self.assertEqual(laboratory_number(lab, "Fax"), "456")
        lab.getPhone = None
        self.assertEqual(laboratory_number(lab, "Phone"), "")
        self.assertRaises(ValueError, laboratory_number, lab, "Mobile")

    def test_fax_only_is_hidden(self):
        self.assertEqual(footer_lines(laboratory_identity(fax="456"), "Phone", "Fax"),
                         [])

    def test_compact_physical_address_preserves_components(self):
        data = laboratory_identity(
            name="Official Lab", postal={"address": "Postal"},
            physical={"address": "Street", "zip": "001", "city": "City",
                      "district": "District", "state": "State", "country": "Country"},
            phone="123", fax="456", website="https://example.invalid")
        self.assertEqual(data["header_address"],
                         ["Street", "001 City, District, State, Country"])
        self.assertEqual(footer_lines(data, "Phone", "Fax"),
                         ["Phone : 123", "https://example.invalid"])

    def test_compact_postal_fallback(self):
        data = laboratory_identity(postal={"address": "Postal", "zip": "001",
                                          "city": "City", "country": "Country"})
        self.assertEqual(data["header_address"], ["Postal", "001 City, Country"])

    def test_all_contact_combinations(self):
        import itertools
        for mask in itertools.product((False, True), repeat=4):
            data = laboratory_identity(**dict(
                (name, value if enabled else "")
                for (name, value), enabled in zip(
                    [("phone", "123"), ("fax", "456"), ("email", "lab@example.invalid"),
                     ("website", "https://example.invalid")], mask)))
            lines = footer_lines(data, "Phone", "Fax")
            expected = []
            contact = u" • ".join(value for enabled, value in (
                (mask[0], u"Phone : 123"),
                (mask[2], u"lab@example.invalid")) if enabled)
            if contact:
                expected.append(contact)
            if mask[3]:
                expected.append(u"https://example.invalid")
            self.assertEqual(lines, expected)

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

    def test_coa_header_and_footer_layout(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        def read(name):
            with io.open(os.path.join(root, "coa", "templates", name),
                         encoding="utf-8") as source:
                return source.read()
        info = read("coa_info.pt")
        self.assertIn("identity/header_address", info)
        self.assertIn("identity/name", info)
        self.assertIn("contact/EmailAddress", info)
        self.assertIn("qrcode", info)
        self.assertNotIn("lab-supervisor", info)
        self.assertNotIn("lab-url", info)
        footer = read("coa_footer.pt")
        self.assertEqual(footer.count("width:74%"), 2)
        self.assertIn("table-layout:fixed", footer)
        self.assertIn("word-wrap:break-word", footer)
        body = read("coa_body.pt")
        self.assertIn("@bottom-right", body)
        self.assertIn("width: 24%", body)
        self.assertIn("counter(pages)", body)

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

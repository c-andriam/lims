# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.worksheet.csv_preview import (
    PreviewError, preview_numeric_results)


class TestPreview(unittest.TestCase):
    headers = ("key", "unit", "value")
    expected = (("A", u"unité", ""), ("B", "mg", ""))
    raw = u'key,unit,value\r\nB,mg,-0.010\r\nA,unité,1.00000000000000001\r\n'

    def preview(self, text, delimiter=",", mark=".", expected=None):
        return preview_numeric_results(
            text.encode("utf8"), self.headers,
            self.expected if expected is None else expected,
            "key", "value", delimiter, mark)

    def test_stable_order_and_exact_precision(self):
        batch = self.preview(self.raw)
        self.assertEqual(batch, (("A", "1.00000000000000001"), ("B", "-0.010")))
        self.assertEqual(self.preview(u"\ufeff" + self.raw), batch)
        self.assertEqual(self.preview(self.raw.replace(",", ";").replace(".", ","),
                                      ";", ","), batch)

    def test_quoted_fields_and_multiline(self):
        raw = u'key,unit,value\nA,"x""y\nz","0,001"\n'
        self.assertEqual(self.preview(raw, ",", ",", (("A", 'x"y\nz', ""),)),
                         (("A", "0.001"),))

    def test_blank_cells_are_omitted_without_deleting_rows(self):
        partial = self.raw.replace("-0.010", "")
        self.assertEqual(self.preview(partial), (("A", "1.00000000000000001"),))
        self.assertEqual(self.preview(partial.replace("1.00000000000000001", "")), ())
        with self.assertRaises(PreviewError):
            self.preview(partial.replace("A,", "B,"))

    def test_both_decimal_marks_in_semicolon_template(self):
        raw = self.raw.replace(",", ";").replace("-0.010", "-0,010")
        self.assertEqual(self.preview(raw, ";", "both"), self.preview(self.raw))

    def test_bad_scope_or_changed_context(self):
        for before, after in (("A,", "B,"), ("B,", "C,"), ("mg", "g"),
                              ("key", "value"), ("B,mg,-0.010\r\n", ""),
                              ("B,mg", "B"), ("A,", " A,")):
            with self.assertRaises(PreviewError):
                self.preview(self.raw.replace(before, after))
        with self.assertRaises(PreviewError):
            self.preview(self.raw, expected=self.expected * 2)

    def test_bad_final_line_rejects_batch_without_echo(self):
        for value in (" ", "NaN", "Inf", "1_2", "=1+1", "<1", "1.2.3",
                      '"1,5"', "1e999", '"1', "10\x00"):
            with self.assertRaises(PreviewError) as caught:
                self.preview(self.raw.replace("1.00000000000000001", value))
            self.assertNotIn("B,mg", str(caught.exception))
        self.assertEqual(self.expected[0][-1], "")

    def test_explicit_error_line(self):
        with self.assertRaises(PreviewError) as caught:
            self.preview(self.raw.replace("mg", "kg"))
        self.assertEqual(caught.exception.line, 2)
        self.assertEqual(caught.exception.reason, "changed_context")

    def test_encoding_and_dialect(self):
        with self.assertRaises(PreviewError):
            preview_numeric_results(b"\xff", self.headers, self.expected,
                                    "key", "value", ",", ".")
        with self.assertRaises(PreviewError):
            self.preview(self.raw, mark="auto")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestPreview)

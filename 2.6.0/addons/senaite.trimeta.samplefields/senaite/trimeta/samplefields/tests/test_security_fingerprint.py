# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security.fingerprint import (
    scientific_fingerprint,
)


class TestSecurityFingerprint(unittest.TestCase):

    def test_deterministic_fingerprint(self):
        data = {"result": "0.0266666666667"}

        self.assertEqual(
            scientific_fingerprint(data),
            scientific_fingerprint(data),
        )

    def test_sha256_length(self):
        self.assertEqual(
            len(scientific_fingerprint({"result": "1.00"})),
            64,
        )

    def test_dictionary_order_independent(self):
        self.assertEqual(
            scientific_fingerprint({
                "result": "1.25", "unit": "%"
            }),
            scientific_fingerprint({
                "unit": "%", "result": "1.25"
            }),
        )

    def test_raw_precision_preserved(self):
        self.assertNotEqual(
            scientific_fingerprint({
                "result": "0.0266666666667"
            }),
            scientific_fingerprint({
                "result": "0.03"
            }),
        )

    def test_unit_change_detected(self):
        self.assertNotEqual(
            scientific_fingerprint({
                "result": "10", "unit": "mg"
            }),
            scientific_fingerprint({
                "result": "10", "unit": "g"
            }),
        )

    def test_repetition_change_detected(self):
        self.assertNotEqual(
            scientific_fingerprint({
                "repetitions": ["1.20", "1.30"]
            }),
            scientific_fingerprint({
                "repetitions": ["1.20", "1.40"]
            }),
        )

    def test_repetition_order_preserved(self):
        self.assertNotEqual(
            scientific_fingerprint({
                "repetitions": ["1.20", "1.30"]
            }),
            scientific_fingerprint({
                "repetitions": ["1.30", "1.20"]
            }),
        )

    def test_unicode_normalization(self):
        self.assertEqual(
            scientific_fingerprint({"unit": u"\u00b0C"}),
            scientific_fingerprint({
                "unit": u"\u00b0C".encode("utf-8")
            }),
        )

    def test_float_rejected(self):
        with self.assertRaises(ValueError):
            scientific_fingerprint({"result": 0.03})

    def test_non_finite_rejected(self):
        for value in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                scientific_fingerprint({"result": value})

    def test_empty_payload_rejected(self):
        with self.assertRaises(ValueError):
            scientific_fingerprint({})

    def test_invalid_dictionary_key(self):
        with self.assertRaises(ValueError):
            scientific_fingerprint({1: "result"})

    def test_unsupported_value_rejected(self):
        with self.assertRaises(ValueError):
            scientific_fingerprint({"result": object()})


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestSecurityFingerprint
    )

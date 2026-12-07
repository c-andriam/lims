# -*- coding: utf-8 -*-

import unittest

from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
    required_verification_counts,
)


class Sample(object):

    portal_type = "AnalysisRequest"

    def __init__(self, uid):
        self.uid = uid
        self.contained = []
        self.listed = []

    def UID(self):
        return self.uid

    def objectValues(self):
        return self.contained

    def getAnalyses(self):
        return self.listed


class Analysis(object):

    portal_type = "Analysis"

    def __init__(self, uid, parent, count=1):
        self.uid = uid
        self.parent = parent
        self.count = count

    def UID(self):
        return self.uid

    def getRequest(self):
        return self.parent

    def getNumberOfRequiredVerifications(self):
        return self.count


class TestScientificScope(unittest.TestCase):

    def setUp(self):
        self.sample = Sample("SAMPLE-001")

        self.a = Analysis("ANALYSIS-001", self.sample, 1)
        self.b = Analysis("ANALYSIS-002", self.sample, 2)

        self.sample.contained = [self.a, self.b]
        self.sample.listed = [self.b, self.a]

    def resolve(self):
        return resolve_sample_analyses(self.sample)

    def test_consistent_scope(self):
        self.assertEqual(self.resolve(), (self.a, self.b))

    def test_hidden_analysis(self):
        self.sample.listed = [self.a]

        with self.assertRaises(ValueError):
            self.resolve()

    def test_foreign_analysis(self):
        other = Sample("SAMPLE-002")

        self.sample.listed.append(
            Analysis("ANALYSIS-003", other)
        )

        with self.assertRaises(ValueError):
            self.resolve()

    def test_wrong_parent(self):
        self.a.parent = Sample("SAMPLE-002")

        with self.assertRaises(ValueError):
            self.resolve()

    def test_duplicate_contained_analysis(self):
        self.sample.contained.append(self.a)

        with self.assertRaises(ValueError):
            self.resolve()

    def test_duplicate_listed_analysis(self):
        self.sample.listed.append(self.a)

        with self.assertRaises(ValueError):
            self.resolve()

    def test_empty_scope(self):
        self.sample.contained = []
        self.sample.listed = []

        with self.assertRaises(ValueError):
            self.resolve()

    def test_invalid_sample_type(self):
        self.sample.portal_type = "Client"

        with self.assertRaises(ValueError):
            self.resolve()

    def test_native_requirements(self):
        self.assertEqual(
            required_verification_counts(self.resolve()),
            {
                "ANALYSIS-001": 1,
                "ANALYSIS-002": 2,
            }
        )

    def test_invalid_requirements(self):
        for count in (0, -1, True, None, "2", 1.5):
            self.a.count = count

            with self.assertRaises(ValueError):
                required_verification_counts(self.resolve())

    def test_duplicate_requirement(self):
        with self.assertRaises(ValueError):
            required_verification_counts((self.a, self.a))

    def test_empty_requirements(self):
        with self.assertRaises(ValueError):
            required_verification_counts(())


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestScientificScope
    )

# -*- coding: utf-8 -*-

import unittest

from senaite.trimeta.samplefields.security import scientific_scope

from senaite.trimeta.samplefields.security.scientific_scope import (
    resolve_sample_analyses,
    required_verification_counts,
)


class FakeBrain(object):

    def __init__(self, obj):
        self.obj = obj
        self.UID = obj.UID()

    def getPath(self):
        return getattr(
            self.obj,
            "catalog_path",
            "/".join(self.obj.getPhysicalPath()),
        )


class FakeCatalog(object):

    def __init__(self, sample):
        self.sample = sample

    def unrestrictedSearchResults(self, **query):

        if query.get("portal_type") != "Analysis":
            raise ValueError("Incorrect catalog type")

        if "getAncestorsUIDs" in query:
            if query["getAncestorsUIDs"] != self.sample.UID():
                raise ValueError("Incorrect ancestor query")

            items = getattr(
                self.sample,
                "ancestor_listed",
                self.sample.listed,
            )

        elif "path" in query:
            expected = "/".join(self.sample.getPhysicalPath())

            if query["path"]["query"] != expected:
                raise ValueError("Incorrect path query")

            items = self.sample.listed

        else:
            raise ValueError("Missing scientific catalog query")

        return [FakeBrain(obj) for obj in items]


class FakeAPI(object):

    def __init__(self, sample):
        self.sample = sample

    def get_tool(self, name):
        if name != "senaite_catalog_analysis":
            raise ValueError("Unexpected catalog")
        return FakeCatalog(self.sample)

    @staticmethod
    def get_object(brain):
        return brain.obj


class Sample(object):

    portal_type = "AnalysisRequest"

    def __init__(self, uid):
        self.uid = uid
        self.contained = []
        self.listed = []

    def UID(self):
        return self.uid

    def getPhysicalPath(self):
        return ("", "site", "clients", self.uid)

    def getParentAnalysisRequest(self):
        return None

    def getPrimaryAnalysisRequest(self):
        return None

    def getDescendants(self, all_descendants=False):
        return []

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

    def getPhysicalPath(self):
        return self.parent.getPhysicalPath() + (self.uid,)

    def getRequest(self):
        return self.parent

    def getNumberOfRequiredVerifications(self):
        return self.count


class TestScientificScope(unittest.TestCase):

    def setUp(self):
        self.sample = Sample("SAMPLE-001")

        self.addCleanup(
            setattr, scientific_scope, "api",
            scientific_scope.api,
        )

        self.addCleanup(
            setattr, scientific_scope, "base_object",
            scientific_scope.base_object,
        )

        scientific_scope.api = FakeAPI(self.sample)
        scientific_scope.base_object = lambda obj: obj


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

    def test_stale_restricted_accessor_does_not_hide_scope(self):
        self.sample.getAnalyses = lambda: []
        self.assertEqual(self.resolve(), (self.a, self.b))

    def test_missing_ancestor_index_rejected(self):
        self.sample.ancestor_listed = [self.a]

        with self.assertRaises(ValueError):
            self.resolve()

    def test_foreign_ancestor_entry_rejected(self):
        other = Sample("SAMPLE-002")

        self.sample.ancestor_listed = [
            self.a, self.b,
            Analysis("ANALYSIS-003", other),
        ]

        with self.assertRaises(ValueError):
            self.resolve()

    def test_incorrect_catalog_path_rejected(self):
        self.a.catalog_path = "/incorrect/path"

        with self.assertRaises(ValueError):
            self.resolve()

    def test_different_object_with_same_uid_rejected(self):
        replacement = Analysis(
            self.a.UID(), self.sample
        )

        self.sample.listed = [replacement, self.b]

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

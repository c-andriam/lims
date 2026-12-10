# -*- coding: utf-8 -*-
import unittest

from senaite.trimeta.samplefields.security import scientific_scope
from senaite.trimeta.samplefields.security.lifecycle import (
    initialize_created_sample,
    verify_created_sample,
)
from senaite.trimeta.samplefields.security.ledger import (
    read_ledger,
)
from senaite.trimeta.samplefields.security.snapshot import (
    SCIENTIFIC_ACCESSORS,
    analysis_graph_fingerprint,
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


class User(object):

    def __init__(self, actor_id, roles):
        self.actor_id = actor_id
        self.roles = roles

    def getId(self):
        return self.actor_id

    def getRolesInContext(self, context):
        return self.roles


class SecurityManager(object):

    def __init__(self, user):
        self.user = user

    def getUser(self):
        return self.user


class ResultField(object):

    def get(self, analysis):
        return analysis.result


class Analysis(object):

    portal_type = "Analysis"

    def __init__(self, sample):
        self.sample = sample
        self.result = ""
        self.retested = False

    def UID(self):
        return "ANALYSIS-001"

    def getPhysicalPath(self):
        return self.sample.getPhysicalPath() + (self.UID(),)

    def getRequest(self):
        return self.sample

    def getField(self, name):
        if name != "Result":
            raise ValueError("Unexpected field")
        return ResultField()

    def getMethod(self):
        return None

    def getInstrument(self):
        return None

    def getCalculation(self):
        return None

    def getDependencies(self):
        return []

    def getNumberOfRequiredVerifications(self):
        return 1

    def isRetested(self):
        return self.retested

    def getRetestOf(self):
        return None

    def getResult(self):
        return self.result

    def __getattr__(self, name):
        accessors = dict(SCIENTIFIC_ACCESSORS).values()
        if name in accessors:
            return lambda: None
        raise AttributeError(name)


class Sample(object):

    portal_type = "AnalysisRequest"

    def __init__(self):
        self.parent = None
        self.primary = None
        self.descendants = []
        self.analyses = [Analysis(self)]
        self.listed = self.analyses

    def UID(self):
        return "SAMPLE-001"

    def getPhysicalPath(self):
        return ("", "site", "clients", self.UID())

    def objectValues(self):
        return self.analyses

    def getAnalyses(self):
        return self.listed

    def getParentAnalysisRequest(self):
        return self.parent

    def getPrimaryAnalysisRequest(self):
        return self.primary

    def getDescendants(self, all_descendants=False):
        return self.descendants


class TestScientificLifecycle(unittest.TestCase):

    def setUp(self):
        original = scientific_scope.api
        self.addCleanup(
            setattr, scientific_scope, "api", original
        )
        self.sample = Sample()

        self.addCleanup(
            setattr, scientific_scope, "base_object",
            scientific_scope.base_object,
        )

        scientific_scope.api = FakeAPI(self.sample)
        scientific_scope.base_object = lambda obj: obj
        self.user = User(
            "CREATOR-001",
            ("Authenticated", "Analyst"),
        )
        self.manager = SecurityManager(self.user)

    def initialize(self):
        return initialize_created_sample(
            self.sample, self.manager
        )

    def assert_initialization_denied(self):
        with self.assertRaises(ValueError):
            self.initialize()
        self.assertIsNone(read_ledger(self.sample))

    def test_initial_revision(self):
        snapshot = self.initialize()
        self.assertEqual(snapshot[0], "SAMPLE-001")
        self.assertEqual(snapshot[1], 1)
        self.assertEqual(
            read_ledger(self.sample)["snapshot"],
            snapshot,
        )

    def test_fingerprint_matches_scientific_data(self):
        self.sample.analyses[0].result = "12.345"
        snapshot = self.initialize()
        self.assertEqual(
            snapshot[2],
            analysis_graph_fingerprint(
                self.sample.analyses
            ),
        )

    def test_new_ledger_metadata_version(self):
        self.initialize()

        record = read_ledger(self.sample)

        self.assertEqual(record["metadata_lock_version"], 1)
        self.assertEqual(record["result_metadata_locks"], ())

    def test_initial_result_metadata_lock(self):
        self.sample.analyses[0].result = "12.345"

        self.initialize()

        self.assertEqual(
            read_ledger(self.sample)["result_metadata_locks"],
            ("ANALYSIS-001",),
        )

    def test_initial_zero_metadata_lock(self):
        self.sample.analyses[0].result = "0"

        self.initialize()

        self.assertEqual(
            read_ledger(self.sample)["result_metadata_locks"],
            ("ANALYSIS-001",),
        )

    def test_authenticated_creator_is_recorded(self):
        self.initialize()
        record = read_ledger(self.sample)
        self.assertEqual(
            record["revisions"][0]["actor_id"],
            "CREATOR-001",
        )

    def test_duplicate_initialization_denied(self):
        snapshot = self.initialize()
        with self.assertRaises(ValueError):
            self.initialize()
        self.assertEqual(
            read_ledger(self.sample)["snapshot"],
            snapshot,
        )

    def test_missing_actor_denied(self):
        self.user.actor_id = None
        self.assert_initialization_denied()

    def test_anonymous_actor_denied(self):
        self.user.roles = ("Anonymous",)
        self.assert_initialization_denied()

    def test_empty_scope_denied(self):
        self.sample.analyses = []
        self.sample.listed = []
        self.assert_initialization_denied()

    def test_inconsistent_scope_denied(self):
        self.sample.listed = []
        self.assert_initialization_denied()

    def test_partition_denied(self):
        self.sample.parent = object()
        self.assert_initialization_denied()

    def test_secondary_sample_denied(self):
        self.sample.primary = object()
        self.assert_initialization_denied()

    def test_sample_with_descendants_denied(self):
        self.sample.descendants = [object()]
        self.assert_initialization_denied()

    def test_retested_analysis_denied(self):
        self.sample.analyses[0].retested = True
        self.assert_initialization_denied()



    def test_valid_initial_evidence(self):
        snapshot = self.initialize()

        self.assertEqual(
            verify_created_sample(
                self.sample, self.manager
            ),
            snapshot,
        )

    def test_verification_does_not_modify_ledger(self):
        self.initialize()

        before = read_ledger(self.sample)

        verify_created_sample(
            self.sample, self.manager
        )

        self.assertEqual(
            read_ledger(self.sample),
            before,
        )

    def test_missing_ledger_is_not_reconstructed(self):
        self.assertIsNone(read_ledger(self.sample))

        with self.assertRaises(ValueError):
            verify_created_sample(
                self.sample, self.manager
            )

        self.assertIsNone(read_ledger(self.sample))

    def test_incorrect_creator_is_rejected(self):
        self.initialize()

        before = read_ledger(self.sample)

        self.user.actor_id = "OTHER-OPERATOR"

        with self.assertRaises(ValueError):
            verify_created_sample(
                self.sample, self.manager
            )

        self.assertEqual(
            read_ledger(self.sample),
            before,
        )

    def test_changed_scientific_data_is_rejected(self):
        self.initialize()

        before = read_ledger(self.sample)

        self.sample.analyses[0].result = "42.25"

        with self.assertRaises(ValueError):
            verify_created_sample(
                self.sample, self.manager
            )

        self.assertEqual(
            read_ledger(self.sample),
            before,
        )

    def test_anonymous_verification_is_rejected(self):
        self.initialize()

        before = read_ledger(self.sample)

        self.user.roles = ("Anonymous",)

        with self.assertRaises(ValueError):
            verify_created_sample(
                self.sample, self.manager
            )

        self.assertEqual(
            read_ledger(self.sample),
            before,
        )


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(
        TestScientificLifecycle
    )

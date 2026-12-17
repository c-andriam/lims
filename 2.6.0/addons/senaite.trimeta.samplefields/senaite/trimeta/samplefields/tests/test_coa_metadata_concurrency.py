# -*- coding: utf-8 -*-
"""Two independent ZODB transactions competing for one metadata decision."""
import unittest
import transaction
from persistent.mapping import PersistentMapping
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from ZODB.POSException import ConflictError
from senaite.trimeta.samplefields.security.ledger import (
    initialize, approve, current_approval, read_ledger, renew_coa_metadata)
from senaite.trimeta.samplefields.security.fingerprint import scientific_fingerprint

FACTS = dict(capabilities=("approve_final",), authenticated=True, native_allowed=True,
             scope_allowed=True, state_allowed=True, contributors=("qa_analyst",),
             technical_verifiers=("qa_verifier",))


class TestMetadataConcurrency(unittest.TestCase):
    def race(self, first):
        db = DB(MappingStorage())
        managers = [transaction.TransactionManager(), transaction.TransactionManager()]
        connections = [db.open(transaction_manager=tm) for tm in managers]
        try:
            managers[0].begin()
            root = connections[0].root()
            root["sample"] = PersistentMapping()
            sample = root["sample"]
            snapshot = initialize(sample, "QA-COA", "a"*64, "qa_analyst")
            previous = approve(sample, snapshot, actor_id="qa_approver", **FACTS)
            digest = scientific_fingerprint(previous)
            managers[0].commit()
            for tm in managers:
                tm.begin()
            decisions = []
            for index, connection in enumerate(connections):
                sample = connection.root()["sample"]
                decisions.append(renew_coa_metadata(
                    sample, snapshot, digest, "b"*64, "QA competing review",
                    actor_id="qa_approver_%d" % index, **FACTS))
            managers[first].commit()
            with self.assertRaises(ConflictError):
                managers[1-first].commit()
            managers[1-first].abort()
            managers[0].begin()
            sample = connections[0].root()["sample"]
            record = read_ledger(sample)
            self.assertEqual(record["snapshot"], snapshot)
            self.assertEqual(record["approvals"], (previous, decisions[first]))
            self.assertEqual(current_approval(sample), decisions[first])
            with self.assertRaises(ValueError):
                renew_coa_metadata(sample, snapshot, digest, "b"*64, "QA stale review",
                                   actor_id="qa_approver_other", **FACTS)
            self.assertEqual(read_ledger(sample), record)
        finally:
            for tm in managers:
                tm.abort()
            for connection in connections:
                connection.close()
            db.close()

    def test_first_commit_wins(self):
        for first in (0, 1):
            self.race(first)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestMetadataConcurrency)

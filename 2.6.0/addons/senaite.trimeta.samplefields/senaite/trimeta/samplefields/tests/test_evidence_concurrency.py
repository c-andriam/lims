# -*- coding: utf-8 -*-
"""Race stock associations and COA edition numbers in isolated ZODB."""
import unittest
import transaction
from persistent.mapping import PersistentMapping
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from ZODB.POSException import ConflictError
from senaite.trimeta.samplefields import inventory
from senaite.trimeta.samplefields.browser.reagent_links import ATTRIBUTE, history_for
from senaite.trimeta.samplefields.coa.publication import (
    record_generation, generation_label, GenerationLimit)
from senaite.trimeta.samplefields.security.resolver import protect_read


class TestEvidenceConcurrency(unittest.TestCase):
    def setUp(self):
        self.db = DB(MappingStorage())
        self.tm = [transaction.TransactionManager() for _ in range(2)]
        self.connections = [self.db.open(transaction_manager=m) for m in self.tm]
        self.tm[0].begin()
        root = self.connections[0].root()
        root["sample"] = PersistentMapping()
        root["sample"]._trimeta_generations = {"fr": 4}
        row = dict(kind="supply", code="R", category="Solvant", name="QA", lot="A")
        root["stock"] = PersistentMapping(dict(
            revision=1, items={"R": row},
            journal={1: dict(number=1, identifier="R", after=row)}))
        self.tm[0].commit()
        for manager in self.tm:
            manager.begin()

    def tearDown(self):
        for manager in self.tm:
            manager.abort()
        for connection in self.connections:
            connection.close()
        self.db.close()

    def commit_first(self):
        self.tm[0].commit()
        with self.assertRaises(ConflictError):
            self.tm[1].commit()
        self.tm[1].abort()
        self.tm[1].begin()
        return self.connections[1].root()

    def associate(self, index):
        root = self.connections[index].root()
        sample, stock = root["sample"], root["stock"]
        protect_read(sample)
        protect_read(stock)
        history = inventory.link_reagent(history_for(sample), stock, 1,
                                         "2026-12-15", "2026-12-18",
                                         "operator%d" % index, "2026-12-18T08:00:00Z")
        setattr(sample, ATTRIBUTE, history)

    def test_competing_associations(self):
        self.associate(0)
        self.associate(1)
        root = self.commit_first()
        history = history_for(root["sample"])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["actor"], "operator0")
        self.assertEqual(root["stock"]["revision"], 1)
        self.assertRaises(inventory.Refused, self.associate, 1)

    def test_stale_stock_lot_cannot_commit(self):
        self.associate(1)
        stock = self.connections[0].root()["stock"]
        new = dict(stock["items"]["R"], lot="B")
        stock.update(revision=2, items={"R": new},
                     journal={2: dict(number=2, identifier="R", after=new)})
        root = self.commit_first()
        self.assertEqual(history_for(root["sample"]), ())
        self.assertRaises(inventory.Refused, self.associate, 1)

    def test_concurrent_v5_single_winner(self):
        for index, connection in enumerate(self.connections):
            sample = connection.root()["sample"]
            report = PersistentMapping(dict(actor=index))
            record_generation(sample, report, "fr")
            sample["final"] = report
        sample = self.commit_first()["sample"]
        self.assertEqual(generation_label(sample["final"]), "FR-5")
        self.assertEqual(sample["final"]["actor"], 0)
        self.assertRaises(GenerationLimit, record_generation, sample, PersistentMapping(), "fr")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestEvidenceConcurrency)

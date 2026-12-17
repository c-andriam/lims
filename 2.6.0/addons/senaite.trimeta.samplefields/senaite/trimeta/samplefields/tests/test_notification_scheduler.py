# -*- coding: utf-8 -*-
"""Recette du cycle planification -> ZODB -> SMTP local."""
import datetime
import threading
import unittest
import transaction
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from senaite.trimeta.samplefields import notification_policy as policy
from senaite.trimeta.samplefields.notification_storage import fresh
from senaite.trimeta.samplefields.notification_worker import ROOT, transact
from senaite.trimeta.samplefields.notification_scheduler import tick
from senaite.trimeta.samplefields.tests.test_notification_transport import Sink, socketserver


class TestNotificationScheduler(unittest.TestCase):
    def setUp(self):
        self.db = DB(MappingStorage())
        tm = transaction.TransactionManager()
        conn = self.db.open(transaction_manager=tm)
        try:
            tm.begin()
            conn.root()[ROOT] = fresh()
            tm.commit()
        finally:
            tm.abort()
            conn.close()
        self.config = dict(policy.defaults(), enabled=True,
                           categories=("stock", "audit"))
        self.clock = datetime.datetime(2026, 12, 17, 5, 0)
        self.stock = dict(category="stock", reference="QA-SCHED", state_code="low", date="")
        self.audit = dict(category="audit", reference="AUD-00000001",
                          state_code="due", date="2026-12-17")

    def tearDown(self):
        self.db.close()

    def snapshot(self):
        return transact(self.db, lambda store: dict(revision=store["revision"],
                         items=dict(store["items"]), journal=dict(store["journal"])))

    def test_schedule_and_repeat(self):
        server = socketserver.TCPServer(("127.0.0.1", 0), Sink)
        server.scenario, server.commands, server.messages = "accept", [], []
        thread = threading.Thread(target=server.serve_forever)
        thread.daemon = True
        thread.start()
        try:
            port = server.server_address[1]
            rows = [self.stock, self.stock, self.audit]
            self.assertEqual(tick(self.db, policy.defaults(), self.clock, rows,
                                  ("stock",), port)["planned"], 0)
            self.assertEqual(tick(self.db, self.config, self.clock-datetime.timedelta(minutes=1),
                                  rows, ("stock",), port)["planned"], 0)
            self.assertEqual(self.snapshot()["revision"], 0)
            result = tick(self.db, self.config, self.clock, rows, ("stock",), port)
            self.assertEqual((result["planned"], result["created"]), (1, 1))
            self.assertEqual(result["results"][0][1], "simulated_success")
            self.assertEqual(len(server.messages), 1)
            snapshot = self.snapshot()
            self.assertEqual(snapshot["revision"], 3)
            self.assertEqual([snapshot["journal"][n]["after"]["state"] for n in (1,2,3)],
                             ["queued", "in_flight", "simulated_success"])
            repeat = tick(self.db, self.config, self.clock, rows, ("stock",), port)
            self.assertEqual(repeat["created"], 0)
            self.assertEqual(repeat["results"], ())
            self.assertEqual(self.snapshot(), snapshot)
            self.assertEqual(len(server.messages), 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(6)

    def test_failure_no_automatic_retry(self):
        server = socketserver.TCPServer(("127.0.0.1", 0), Sink)
        server.scenario, server.commands, server.messages = "reject", [], []
        thread = threading.Thread(target=server.serve_forever)
        thread.daemon = True
        thread.start()
        try:
            port = server.server_address[1]
            result = tick(self.db, self.config, self.clock, [self.stock], ("stock",), port)
            self.assertEqual(result["results"][0][1], "failed_before_send")
            self.assertEqual(len(server.commands), 2)
            repeat = tick(self.db, self.config, self.clock, [self.stock], ("stock",), port)
            self.assertEqual(repeat["results"], ())
            self.assertEqual(len(server.commands), 2)
            self.assertEqual(self.snapshot()["revision"], 3)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(6)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationScheduler)

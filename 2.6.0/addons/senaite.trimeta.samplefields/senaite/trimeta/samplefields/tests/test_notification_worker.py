# -*- coding: utf-8 -*-
"""Qualification du worker sur ZODB isole et serveur SMTP local."""
import threading
import unittest
import transaction
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from senaite.trimeta.samplefields import notification_queue as queue
from senaite.trimeta.samplefields.notification_storage import fresh
from senaite.trimeta.samplefields.notification_worker import ROOT, run_once, mark_stopped_attempt, transact
from senaite.trimeta.samplefields.inventory import Refused
from senaite.trimeta.samplefields.tests.test_notification_transport import Sink, socketserver


class TestNotificationWorker(unittest.TestCase):
    def setUp(self):
        self.db = DB(MappingStorage())
        manager = transaction.TransactionManager()
        conn = self.db.open(transaction_manager=manager)
        try:
            manager.begin()
            store = fresh()
            conn.root()[ROOT] = store
            row = queue.enqueue(store, dict(category="stock", reference="QA-WORKER",
                                state_code="low", date=""), "2026-12-17",
                                "qa_sink", 0, "qa", "now")
            self.key = row["id"]
            manager.commit()
        finally:
            manager.abort()
            conn.close()

    def tearDown(self):
        self.db.close()

    def read(self):
        return transact(self.db, lambda store: store["items"][self.key])

    def test_smtp_after_durable_claim(self):
        owner = self
        class ObservingSink(Sink):
            def handle(self):
                self.server.observed.append(owner.read()["state"])
                Sink.handle(self)
        server = socketserver.TCPServer(("127.0.0.1", 0), ObservingSink)
        server.scenario, server.commands, server.messages, server.observed = "accept", [], [], []
        thread = threading.Thread(target=server.serve_forever)
        thread.daemon = True
        thread.start()
        try:
            result = run_once(self.db, self.key, server.server_address[1])
            self.assertEqual(result["state"], "simulated_success")
            self.assertEqual(self.read(), result)
            self.assertEqual(server.observed, ["in_flight"])
            self.assertEqual(len(server.messages), 1)
            with self.assertRaises(Refused):
                run_once(self.db, self.key, server.server_address[1])
            self.assertEqual(len(server.messages), 1)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(6)

    def test_interrupted_worker(self):
        token = "a"*32
        transact(self.db, lambda store: queue.claim(store, self.key, 1, token, 3, "qa", "now"))
        with self.assertRaises(Refused):
            run_once(self.db, self.key, 2525)
        with self.assertRaises(Refused):
            mark_stopped_attempt(self.db, self.key, "b"*32, "wrong token")
        result = mark_stopped_attempt(self.db, self.key, token, "QA worker stopped")
        self.assertEqual(result["state"], "uncertain")
        self.assertEqual(self.read(), result)
        with self.assertRaises(Refused):
            run_once(self.db, self.key, 2525)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationWorker)

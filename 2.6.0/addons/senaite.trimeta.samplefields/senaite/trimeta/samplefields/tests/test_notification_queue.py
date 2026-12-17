# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields import notification_queue as queue
from senaite.trimeta.samplefields.inventory import Refused


class TestNotificationQueue(unittest.TestCase):
    def setUp(self):
        self.store = queue.fresh()
        self.alert = dict(category="stock", reference="QA-1", state_code="low", date="")
        self.row = queue.enqueue(self.store, self.alert, "2026-12-17", "qa_sink", 0, "qa", "now")
        self.key = self.row["id"]

    def claim(self, token="a"*32, maximum=3):
        return queue.claim(self.store, self.key, self.store["revision"],
                           token, maximum, "qa", "now")

    def finish(self, state, token="a"*32, reason="test"):
        return queue.finish(self.store, self.key, self.store["revision"], token,
                            state, reason, "qa", "now")

    def test_deduplication_route_and_revision(self):
        self.assertEqual(queue.enqueue(self.store, self.alert, "2026-12-17", "qa_sink",
                                       1, "qa", "now"), self.row)
        self.assertEqual(self.store["revision"], 1)
        with self.assertRaises(Refused):
            queue.enqueue(self.store, self.alert, "2026-12-17", "qa_sink", 0, "qa", "now")
        other = queue.enqueue(self.store, self.alert, "2026-12-17", "qa_other", 1, "qa", "now")
        self.assertNotEqual(other["id"], self.key)

    def test_retry_and_final_success(self):
        self.claim()
        self.finish("failed_before_send")
        with self.assertRaises(Refused):
            self.claim()
        with self.assertRaises(Refused):
            self.claim("b"*32, 1)
        self.claim("b"*32)
        with self.assertRaises(Refused):
            self.finish("simulated_success")
        self.finish("simulated_success", "b"*32, "")
        with self.assertRaises(Refused):
            self.claim("c"*32)
        self.assertEqual(self.store["items"][self.key]["attempts"], 2)
        self.assertEqual(self.store["journal"][1]["after"]["state"], "queued")
        self.assertEqual(self.store["journal"][5]["after"]["state"], "simulated_success")

    def test_uncertain_cannot_retry(self):
        self.claim()
        with self.assertRaises(Refused):
            self.claim("b"*32)
        queue.abandon(self.store, self.key, 2, "a"*32, "interrupted", "qa", "now")
        with self.assertRaises(Refused):
            self.claim("b"*32)
        self.assertEqual(self.store["revision"], 3)

    def test_no_real_mode(self):
        self.store["mode"] = "live"
        with self.assertRaises(Refused):
            self.claim()


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationQueue)

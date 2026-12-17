# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields import notification_config as config
from senaite.trimeta.samplefields.inventory import Refused


class TestNotificationConfig(unittest.TestCase):
    def test_defaults_and_history(self):
        store = config.fresh()
        self.assertFalse(store["config"]["enabled"])
        first = dict(store["config"], enabled=True, categories=("stock",))
        config.update(store, 0, first, "qa", "now", "QA activation")
        second = dict(first, enabled=False)
        config.update(store, 1, second, "qa2", "later", "QA stop")
        self.assertEqual(store["revision"], 2)
        self.assertFalse(store["config"]["enabled"])
        self.assertEqual(store["journal"][1]["after"], store["journal"][2]["before"])
        self.assertEqual(store["journal"][2]["actor"], "qa2")
        first["enabled"] = False
        self.assertTrue(store["journal"][1]["after"]["enabled"])

    def test_refusals(self):
        store = config.fresh()
        for expected, payload, actor, reason in (
            (1, dict(store["config"], hour=9), "qa", "test"),
            (0, dict(store["config"], mode="live"), "qa", "test"),
            (0, dict(store["config"], hour=9), "qa", ""),
            (0, dict(store["config"], hour=9), "", "test"),
            (0, store["config"], "qa", "test")):
            with self.assertRaises(Refused):
                config.update(store, expected, payload, actor, "now", reason)
            self.assertEqual(store["revision"], 0)
            self.assertEqual(store["journal"], {})


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestNotificationConfig)

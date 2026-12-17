# -*- coding: utf-8 -*-
"""Concurrence ZODB des registres d'audit, sur stockage isole."""
import unittest
import transaction
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from ZODB.POSException import ConflictError
from senaite.trimeta.samplefields.browser.audit import fresh, persist, close_audit
from senaite.trimeta.samplefields.browser.corrective import persist as action_persist
from senaite.trimeta.samplefields.inventory import Refused

NOW = "2026-12-17 12:00:00"
AUDIT = dict(date="2026-12-17", auditor="QA auditor", audited="QA unit",
             observation="", finding="QA gap", recommendation="", next_date="")
ACTION = dict(title="QA correction", responsible="QA", start="2026-12-17",
              due="2026-12-18", progress="100", evidence="QA proof")


class TestAuditConcurrency(unittest.TestCase):
    def race(self, operation, close_first, initial_action=True):
        db = DB(MappingStorage())
        tm1, tm2 = transaction.TransactionManager(), transaction.TransactionManager()
        c1 = db.open(transaction_manager=tm1)
        c2 = db.open(transaction_manager=tm2)
        try:
            tm1.begin()
            root = c1.root()
            audits = fresh()
            root["audits"] = audits
            parent = persist(audits, "create", "", 0,
                             AUDIT if initial_action else dict(AUDIT, finding=""),
                             "qa_author", NOW)["id"]
            key = ""
            if initial_action:
                actions = fresh()
                root["actions"] = actions
                key = action_persist(actions, audits, "create", parent, "", 0,
                                     ACTION, "qa_author", NOW)["id"]
                action_persist(actions, audits, "verify", parent, key, 1,
                               dict(outcome="effective", reason="QA check"), "qa_reviewer", NOW)
            tm1.commit()
            tm1.begin()
            tm2.begin()
            ar1, ar2 = c1.root()["audits"], c2.root()["audits"]
            ac1, ac2 = c1.root().get("actions"), c2.root().get("actions")
            revision = 2 if initial_action else 0
            close_audit(ar1, ac1, parent, 1, revision, "QA close", "qa_reviewer", NOW)
            if ac2 is None:
                ac2 = fresh()
                c2.root()["actions"] = ac2
            action_persist(ac2, ar2, operation, parent,
                           key if operation == "update" else "", revision,
                           dict(ACTION, progress="90"), "qa_author", NOW)
            winner, loser = (tm1, tm2) if close_first else (tm2, tm1)
            winner.commit()
            with self.assertRaises(ConflictError):
                loser.commit()
            loser.abort()
            tm1.begin()
            root = c1.root()
            audits, actions = root["audits"], root.get("actions")
            record = audits["items"][parent]
            if close_first:
                self.assertEqual(audits["revision"], 2)
                self.assertEqual(audits["journal"][2]["after"], record)
                self.assertEqual(record["closure"]["actions"],
                                 ((key, 2),) if initial_action else ())
                if initial_action:
                    self.assertEqual(actions["revision"], 2)
                    self.assertEqual(actions["items"][key]["progress"], 100)
                    self.assertEqual(actions["items"][key]["verification"]["outcome"], "effective")
                else:
                    self.assertIsNone(actions)
                with self.assertRaises(Refused):
                    action_persist(actions if actions is not None else fresh(),
                                   audits, "create", parent, "", revision,
                                   ACTION, "qa_author", NOW)
            else:
                self.assertEqual(audits["revision"], 1)
                self.assertNotIn("closure", record)
                self.assertEqual(actions["revision"], revision+1)
                changed = actions["journal"][revision+1]["after"]
                self.assertEqual(changed["progress"], 90)
                self.assertNotIn("verification", changed)
                self.assertEqual(actions["items"][changed["id"]], changed)
                with self.assertRaises(Refused):
                    close_audit(audits, actions, parent, 1, revision,
                                "QA stale", "qa_reviewer", NOW)
                with self.assertRaises(Refused):
                    close_audit(audits, actions, parent, 1, revision+1,
                                "QA retry", "qa_reviewer", NOW)
                self.assertEqual(audits["revision"], 1)
        finally:
            tm1.abort()
            tm2.abort()
            c1.close()
            c2.close()
            db.close()

    def test_close_vs_update_both_orders(self):
        for close_first in (True, False):
            self.race("update", close_first)

    def test_close_vs_new_action_both_orders(self):
        for close_first in (True, False):
            self.race("create", close_first)

    def test_close_vs_first_action_both_orders(self):
        for close_first in (True, False):
            self.race("create", close_first, initial_action=False)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestAuditConcurrency)

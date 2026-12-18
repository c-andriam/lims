# -*- coding: utf-8 -*-
"""C13 : aucun acteur ou horodatage invente pour une publication."""
import unittest
import base64
import io
import os
import re
from senaite.trimeta.samplefields.coa.publication import (
    publication_details, public_person_name)


def resolve(actor):
    return "NAME-" + actor


class TestCoaPublication(unittest.TestCase):
    def test_bilingual_generation_and_no_reuse(self):
        from senaite.trimeta.samplefields.coa.publication import record_generation, generation_label

        class Record(object):
            pass

        sample, first, other = Record(), Record(), Record()
        record_generation(sample, first, "fr")
        original = sample._trimeta_generations
        record_generation(sample, other, "en")
        self.assertEqual(original, {"fr": 1})
        self.assertEqual(generation_label(other), "EN-1")
        self.assertRaises(ValueError, record_generation, sample, first, "fr")
        self.assertRaises(ValueError, record_generation, sample, Record(), "xx")
        for n in range(2, 6):
            report = Record()
            record_generation(sample, report, "fr")
            self.assertEqual(generation_label(report), "FR-%d" % n)
        from senaite.trimeta.samplefields.coa.publication import GenerationLimit
        blocked = Record()
        self.assertRaises(GenerationLimit, record_generation, sample, blocked, "fr")
        self.assertRaises(GenerationLimit, record_generation, sample, blocked, "en")
        self.assertEqual(generation_label(blocked), "")
        self.assertEqual(generation_label(report), "FR-5")
        self.assertEqual(sample._trimeta_generations, {"fr": 5, "en": 1})
        self.assertRaises(GenerationLimit, record_generation, sample, blocked, "en", "5")
        self.assertEqual(generation_label(first), "FR-1")
        self.assertEqual(generation_label(Record()), "")
        sample._trimeta_generations = {"fr": True}
        self.assertRaises(ValueError, record_generation, sample, Record(), "fr")

    def test_declared_legacy_version_is_a_floor(self):
        from senaite.trimeta.samplefields.coa.publication import next_generation, GenerationLimit
        self.assertEqual(next_generation(object(), "fr", "4"), 5)
        self.assertRaises(GenerationLimit, next_generation, object(), "fr", "5")
        self.assertRaises(ValueError, next_generation, object(), "fr", "0")

    def test_publish_uses_real_event_not_generator(self):
        data = publication_details("published", [
            {"action": "publish", "time": 3, "actor": "publisher",
             "review_state": "published"},
            {"action": "verify", "time": 2, "actor": "validator"},
        ], resolve)
        self.assertEqual(data, {"status": "published", "date": 3,
                                "actor": "publisher", "fullname": "NAME-publisher",
                                "action": "publish"})

    def test_latest_republish_not_original_publish(self):
        data = publication_details("published", [
            {"action": "republish", "actor": "second", "time": 5},
            {"action": "publish", "actor": "first", "time": 3},
        ], resolve)
        self.assertEqual((data["date"], data["actor"], data["action"]),
                         (5, "second", "republish"))

    def test_prepublish_and_non_publication_events_are_ignored(self):
        data = publication_details("published", [
            {"action": "prepublish", "actor": "preview", "time": 5},
            {"action": "publish", "actor": "publisher", "time": 3},
        ], resolve)
        self.assertEqual((data["date"], data["actor"]), (3, "publisher"))

    def test_unpublished_samples_do_not_inherit_old_publication(self):
        for state in ("verified", "to_be_verified", "sample_received",
                      "invalid", "cancelled", "rejected"):
            data = publication_details(state, [
                {"action": "publish", "actor": "old", "time": 1},
            ], resolve)
            self.assertEqual(data["status"], "unpublished")
            self.assertIsNone(data["date"])
            self.assertEqual(data["fullname"], "")

    def test_unknown_state_is_not_claimed_unpublished(self):
        data = publication_details("", [], resolve)
        self.assertEqual(data["status"], "unknown")
        self.assertIsNone(data["date"])

    def test_no_publication_event_in_current_cycle(self):
        for boundary in ("verify", "retract", "invalidate", "reject"):
            data = publication_details("published", [
                {"action": boundary, "time": 4},
                {"action": "publish", "actor": "old", "time": 2},
            ], resolve)
            self.assertIsNone(data["date"])
            self.assertEqual(data["fullname"], "")

    def test_incomplete_latest_event_is_not_completed_from_older_one(self):
        def forbidden(actor):
            raise AssertionError("No actor must not resolve")
        data = publication_details("published", [
            {"action": "republish", "time": 5},
            {"action": "publish", "actor": "old", "time": 3},
        ], forbidden)
        self.assertEqual(data["date"], 5)
        self.assertEqual(data["fullname"], "")
        data = publication_details("published", [
            {"action": "republish", "actor": "new"},
            {"action": "publish", "actor": "old", "time": 3},
        ], resolve)
        self.assertIsNone(data["date"])
        self.assertEqual(data["fullname"], "NAME-new")

    def test_inconsistent_target_state_is_not_a_publication(self):
        data = publication_details("published", [
            {"action": "publish", "review_state": "verified", "time": 3},
        ], resolve)
        self.assertIsNone(data["date"])

    def test_missing_history_never_invents_timestamp(self):
        data = publication_details("published", [], resolve)
        self.assertEqual(data["status"], "published")
        self.assertIsNone(data["date"])
        self.assertEqual(data["fullname"], "")

    def test_deleted_account_and_email_login(self):
        for actor, name in (("former-user", "former-user"),
                            ("former@example.com", "")):
            data = publication_details("published", [
                {"action": "publish", "actor": actor, "time": 3},
            ], lambda actor: "")
            self.assertEqual(data["fullname"], name)
        self.assertEqual(public_person_name("Name <a@b.test>", "login"), "login")
        self.assertEqual(public_person_name("a@b.test", "Name"), "Name")
        self.assertEqual(public_person_name(None, ""), "")

    def test_responsible_personnel_uses_same_publication_as_summary(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(root, "coa", "templates", "coa_body.pt")
        with io.open(path, encoding="utf-8") as source:
            body = source.read()
        self.assertEqual(body.count("view.get_coa_traceability(model)"), 1)
        row = re.search(r'<tr class="trimeta-coa-publisher".*?</tr>',
                        body, re.S).group()
        self.assertIn("publication['status'] == 'published'", row)
        self.assertIn("publication['fullname']", row)
        self.assertIn('tal:content="publication/fullname"', row)
        self.assertIn(u"view.coa_text(u'Published by', u'Publié par')", row)
        for forbidden in ("current_user", "generator", "mailto:", "email", "Signature"):
            self.assertNotIn(forbidden, row)
        self.assertIn("manager/Signature", body)

    def test_coa_titles_and_icons_are_black(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        icons = []
        for name in ("coa_body.pt", "results.pt"):
            with io.open(os.path.join(root, "coa", "templates", name),
                         encoding="utf-8") as source:
                content = source.read()
            self.assertNotIn("#344b39", content)
            self.assertNotIn("#243b2c", content)
            self.assertNotIn("#edf1eb", content)
            self.assertIn("#000000", content)
            for payload in re.findall(r"data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)", content):
                svg = base64.b64decode(payload).decode("ascii")
                self.assertIn('stroke="#000000"', svg)
                icons.append(svg)
        self.assertEqual(len(icons), 5)

    def test_independent_samples(self):
        first = publication_details("published", [
            {"action": "publish", "actor": "first", "time": 3},
        ], resolve)
        second = publication_details("verified", [], resolve)
        self.assertEqual(first["actor"], "first")
        self.assertEqual(second["actor"], "")
        self.assertIsNone(second["date"])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCoaPublication)

# -*- coding: utf-8 -*-
"""Raccordement de la validation aux API natives, sans ecriture."""
import unittest
from senaite.trimeta.samplefields.coa import reportview


class Model(object):
    instance = object()
    FinalValidator = 'A designated contact is not a workflow actor'


class User(object):
    def getProperty(self, name, default=''):
        return 'Recorded Validator' if name == 'fullname' else default


class TestCoaValidationWiring(unittest.TestCase):
    def patch(self, name, value):
        self.addCleanup(setattr, reportview.api, name, getattr(reportview.api, name))
        setattr(reportview.api, name, value)

    def setUp(self):
        self.patch('get_review_status', lambda sample: 'published')
        self.patch('get_review_history', lambda sample: [
            {'action':'publish','actor':'publisher','time':4},
            {'action':'verify','actor':'validator','time':3}])
        self.patch('get_user', lambda actor: User())

    def test_report_uses_validation_actor_instead_of_current_user_or_designated_contact(self):
        data = reportview.CoaValidationMixin().get_coa_validation(Model())
        self.assertEqual((data['date'], data['actor'], data['fullname']),
                         (3, 'validator', 'Recorded Validator'))

    def test_deleted_account_keeps_its_recorded_login(self):
        self.patch('get_user', lambda actor: None)
        data = reportview.CoaValidationMixin().get_coa_validation(Model())
        self.assertEqual(data['fullname'], 'validator')

    def test_incomplete_history_does_not_fall_back_to_designated_contact(self):
        self.patch('get_review_history', lambda sample: [])
        data = reportview.CoaValidationMixin().get_coa_validation(Model())
        self.assertTrue(data['verified'])
        self.assertEqual(data['fullname'], '')
        self.assertIsNone(data['date'])

    def test_validation_and_publication_use_one_history_read(self):
        calls = []
        def history(sample):
            calls.append(sample)
            return [{"action": "publish", "actor": "publisher", "time": 4},
                    {"action": "verify", "actor": "validator", "time": 3}]
        self.patch("get_review_history", history)
        data = reportview.CoaValidationMixin().get_coa_traceability(Model())
        self.assertEqual(calls, [Model.instance])
        self.assertEqual(data["validation"]["actor"], "validator")
        self.assertEqual(data["validation"]["date"], 3)
        self.assertEqual(data["publication"]["actor"], "publisher")
        self.assertEqual(data["publication"]["date"], 4)

    def test_unpublished_verified_sample_has_no_publisher(self):
        self.patch("get_review_status", lambda sample: "verified")
        data = reportview.CoaValidationMixin().get_coa_traceability(Model())
        self.assertTrue(data["validation"]["verified"])
        self.assertEqual(data["publication"]["status"], "unpublished")
        self.assertIsNone(data["publication"]["date"])

    def test_history_failure_never_substitutes_current_user(self):
        def broken(sample):
            raise RuntimeError("test history unavailable")
        self.patch("get_review_history", broken)
        self.patch("get_user", lambda actor: self.fail("Unexpected actor resolution"))
        data = reportview.CoaValidationMixin().get_coa_traceability(Model())
        self.assertEqual(data["publication"]["status"], "published")
        self.assertEqual(data["publication"]["fullname"], "")
        self.assertIsNone(data["publication"]["date"])

    def test_single_and_multi_controllers_have_the_validation_helper(self):
        self.assertTrue(issubclass(reportview.TrimetaSingleReportView, reportview.CoaValidationMixin))
        self.assertTrue(issubclass(reportview.TrimetaMultiReportView, reportview.CoaValidationMixin))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestCoaValidationWiring)

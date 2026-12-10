# -*- coding: utf-8 -*-
"""Contrat de la vue unifiee, avec une ZODB en memoire isolee du site."""
import unittest

from persistent import Persistent
from ZODB import DB
from ZODB.MappingStorage import MappingStorage
from transaction import TransactionManager

from bika.lims.browser.analysisrequest.add2 import ajaxAnalysisRequestAddView
from senaite.trimeta.samplefields.browser import sample_add
from senaite.trimeta.samplefields.browser import sample_submit


from senaite.trimeta.samplefields.security.ledger import (
    initialize,
    read_ledger,
)


class LedgerProbe(Persistent):
    pass


class Context(object):
    def translate(self, message):
        return message


class Request(dict):
    pass


class TestSampleSubmitView(unittest.TestCase):
    """Les erreurs tardives ne doivent jamais conserver un lot partiel."""

    def setUp(self):
        # Une transaction distincte evite de toucher la base des autres tests.
        self.manager = TransactionManager()
        self.database = DB(MappingStorage())
        self.connection = self.database.open(transaction_manager=self.manager)
        self.root = self.connection.root()
        self.manager.commit()
        self.addCleanup(self.database.close)
        self.addCleanup(self.connection.close)
        self.addCleanup(self.manager.abort)
        self.patch(sample_add, "transaction", self.manager)
        self.security_manager = object()
        self.patch(sample_add, "getSecurityManager",
                   lambda: self.security_manager)
        self.patch(sample_submit, "transaction", self.manager)
        self.view = sample_submit.TrimetaSampleSubmitView(Context(), Request())

    def patch(self, obj, name, value):
        previous = getattr(obj, name)
        self.addCleanup(setattr, obj, name, previous)
        setattr(obj, name, value)

    def write_partial(self):
        self.root["probe"] = "partial"
        self.manager.savepoint(optimistic=True)

    def test_registered_class_rejects_empty_records(self):
        with self.assertRaises(ValueError):
            self.view.create_samples([])

    def test_no_created_object_rolls_back_writes(self):
        def create_nothing(view, records):
            self.write_partial()
            return []
        self.patch(ajaxAnalysisRequestAddView, "create_samples", create_nothing)
        with self.assertRaises(ValueError):
            self.view.create_samples([{}])
        self.assertNotIn("probe", self.root)

    def test_partial_creation_rolls_back_intermediate_savepoints(self):
        def fail_creation(view, records):
            self.write_partial()
            raise ValueError("second sample failed")
        self.patch(ajaxAnalysisRequestAddView, "create_samples", fail_creation)
        with self.assertRaises(ValueError):
            self.view.create_samples([{}, {}])
        self.assertNotIn("probe", self.root)

    def test_caught_submission_error_rolls_back_writes(self):
        result = {"errors": {"message": "late failure"}}
        def submit_error(view):
            self.write_partial()
            return result
        self.patch(ajaxAnalysisRequestAddView, "ajax_submit", submit_error)
        self.assertEqual(self.view.ajax_submit(), result)
        self.assertNotIn("probe", self.root)

    def test_submission_exception_rolls_back_writes(self):
        def fail_submission(view):
            self.write_partial()
            raise RuntimeError("late exception")
        self.patch(ajaxAnalysisRequestAddView, "ajax_submit", fail_submission)
        with self.assertRaises(RuntimeError):
            self.view.ajax_submit()
        self.assertNotIn("probe", self.root)

    def test_success_preserves_created_objects_and_response(self):
        self.patch(sample_add, "verify_created_sample",
                   lambda sample, manager: None)
        result = {"success": True, "url": "/review"}
        def create_one(view, records):
            self.root["probe"] = "complete"
            self.manager.savepoint(optimistic=True)
            return ["sample"]
        def submit_success(view):
            self.assertEqual(view.create_samples([{}]), ["sample"])
            return result
        self.patch(ajaxAnalysisRequestAddView, "create_samples", create_one)
        self.patch(ajaxAnalysisRequestAddView, "ajax_submit", submit_success)
        self.assertEqual(self.view.ajax_submit(), result)
        self.assertEqual(self.root["probe"], "complete")

    def create_scientific_probe(self, key, initialize_ledger=True):
        sample = LedgerProbe()

        self.root[key] = sample

        if initialize_ledger:
            initialize(
                sample,
                "SAMPLE-" + key.upper(),
                "a" * 64,
                "CREATOR-001",
            )

        return sample

    def verify_scientific_probe(self, sample, manager):
        self.assertIs(manager, self.security_manager)

        record = read_ledger(sample)

        if record is None:
            raise ValueError("Missing initial scientific evidence")

        return record["snapshot"]

    def test_scientific_ledgers_preserved_for_complete_batch(self):
        calls = []
        expected = []

        def create_batch(view, records):
            samples = [
                self.create_scientific_probe("first"),
                self.create_scientific_probe("second"),
            ]

            expected.extend(
                read_ledger(sample) for sample in samples
            )

            self.manager.savepoint(optimistic=True)

            return samples

        def verify_sample(sample, manager):
            calls.append(sample)

            before = read_ledger(sample)

            self.verify_scientific_probe(sample, manager)

            self.assertEqual(
                read_ledger(sample),
                before,
            )

        self.patch(
            ajaxAnalysisRequestAddView,
            "create_samples",
            create_batch,
        )

        self.patch(
            sample_add,
            "verify_created_sample",
            verify_sample,
        )

        samples = self.view.create_samples([{}, {}])

        self.assertEqual(len(samples), 2)
        self.assertEqual(calls, samples)

        self.manager.commit()

        self.assertEqual(
            read_ledger(self.root["first"]),
            expected[0],
        )

        self.assertEqual(
            read_ledger(self.root["second"]),
            expected[1],
        )

    def test_second_verification_failure_rolls_back_complete_batch(self):
        self.root["existing"] = "preserve"

        calls = []

        def create_batch(view, records):
            samples = [
                self.create_scientific_probe("first"),
                self.create_scientific_probe("second"),
            ]

            self.manager.savepoint(optimistic=True)

            return samples

        def verify_sample(sample, manager):
            calls.append(sample)

            self.verify_scientific_probe(sample, manager)

            if len(calls) == 2:
                raise RuntimeError(
                    "Scientific verification failed"
                )

        self.patch(
            ajaxAnalysisRequestAddView,
            "create_samples",
            create_batch,
        )

        self.patch(
            sample_add,
            "verify_created_sample",
            verify_sample,
        )

        with self.assertRaises(RuntimeError):
            self.view.create_samples([{}, {}])

        self.assertEqual(len(calls), 2)

        self.manager.commit()

        self.assertNotIn("first", self.root)
        self.assertNotIn("second", self.root)

        self.assertEqual(
            self.root["existing"],
            "preserve",
        )

    def test_missing_ledger_rejects_entire_batch(self):
        calls = []

        def create_batch(view, records):
            samples = [
                self.create_scientific_probe("first"),
                self.create_scientific_probe(
                    "second",
                    initialize_ledger=False,
                ),
            ]

            self.manager.savepoint(optimistic=True)

            return samples

        def verify_sample(sample, manager):
            calls.append(sample)

            return self.verify_scientific_probe(
                sample,
                manager,
            )

        self.patch(
            ajaxAnalysisRequestAddView,
            "create_samples",
            create_batch,
        )

        self.patch(
            sample_add,
            "verify_created_sample",
            verify_sample,
        )

        with self.assertRaises(ValueError):
            self.view.create_samples([{}, {}])

        self.assertEqual(len(calls), 2)

        self.manager.commit()

        self.assertNotIn("first", self.root)
        self.assertNotIn("second", self.root)

    def test_late_submission_error_rolls_back_scientific_ledger(self):

        def create_one(view, records):
            sample = self.create_scientific_probe("sample")

            self.manager.savepoint(optimistic=True)

            return [sample]

        def submit_error(view):
            samples = view.create_samples([{}])

            self.assertIsNotNone(
                read_ledger(samples[0])
            )

            return {
                "errors": {
                    "message": "late failure",
                },
            }

        self.patch(
            ajaxAnalysisRequestAddView,
            "create_samples",
            create_one,
        )

        self.patch(
            sample_add,
            "verify_created_sample",
            self.verify_scientific_probe,
        )

        self.patch(
            ajaxAnalysisRequestAddView,
            "ajax_submit",
            submit_error,
        )

        result = self.view.ajax_submit()

        self.assertIn("errors", result)

        self.manager.commit()

        self.assertNotIn("sample", self.root)

    def test_native_confirmation_is_preserved(self):
        result = {"confirmation": "confirm existing sample"}
        self.patch(ajaxAnalysisRequestAddView, "ajax_submit", lambda view: result)
        self.assertEqual(self.view.ajax_submit(), result)
        self.assertNotIn("probe", self.root)

    def test_item_code_other_value_is_normalized_before_required_check(self):
        from senaite.trimeta.samplefields.extender import ItemCodeField
        from senaite.core.browser.widgets.selectotherwidget import SelectOtherWidget
        from senaite.core.z3cform.widgets.selectother.widget import OTHER_OPTION_VALUE
        field = ItemCodeField('CodeArticle', required=True, widget=SelectOtherWidget())
        sample = type('Sample', (object,), {'getField': lambda self, name: field})()
        self.view.get_ar = lambda: sample
        self.view.request.update({'CodeArticle-0':[OTHER_OPTION_VALUE, '  V-NEW  '],
                                  'CodeArticle-1':[OTHER_OPTION_VALUE, '  '],
                                  'CodeArticle-2':[OTHER_OPTION_VALUE],
                                  'CodeArticle-3':['V-GNN'],
                                  'Designation-0':'Preserve'})
        self.view.normalize_item_codes()
        self.assertEqual(self.view.request['CodeArticle-0'], 'V-NEW')
        self.assertEqual(self.view.request['CodeArticle-1'], '')
        self.assertEqual(self.view.request['CodeArticle-2'], '')
        self.assertEqual(self.view.request['CodeArticle-3'], 'V-GNN')
        self.assertEqual(self.view.request['Designation-0'], 'Preserve')


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestSampleSubmitView)

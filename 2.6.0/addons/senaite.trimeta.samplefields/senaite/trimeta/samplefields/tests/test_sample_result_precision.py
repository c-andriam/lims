# -*- coding: utf-8 -*-
"""C11 : tests du point d'extension des trois tables echantillon."""
import unittest
from senaite.trimeta.samplefields.browser.sample_results import (
    SampleResultPrecisionMixin, TrimetaLabAnalysesTable,
    TrimetaFieldAnalysesTable, TrimetaQCAnalysesTable)
from senaite.trimeta.samplefields.tests.test_worksheet_precision import Analysis


class NativeTable(object):
    def _folder_item_result(self, brain, item):
        self.native_calls += 1
        item.update(self.native_item)

    def get_object(self, brain):
        self.read_calls += 1
        if self.analysis is None:
            raise AssertionError("Unexpected analysis read")
        return self.analysis


class Table(SampleResultPrecisionMixin, NativeTable):
    pass


class TestSampleResultPrecision(unittest.TestCase):
    def table(self, analysis, native_item, mark=","):
        table = Table()
        table.analysis = analysis
        table.native_item = native_item
        table.native_calls = table.read_calls = 0
        table.dmk = mark
        return table

    def test_classic_permissions_before_mounting_ajax(self):
        from senaite.trimeta.samplefields.browser import multi_results as multi
        from senaite.core.permissions import ViewResults, ManageAnalysisRequests

        class Classic(multi.TrimetaMultiResultsClassic):
            def permitted(self, sample, permission):
                return permission in self.allowed

            def label(self, text):
                return text

        class Sample(object):
            uid = "a" * 32

            def absolute_url(self):
                return u"https://example.org/samples"

        class StubAPI(object):
            get_uid = staticmethod(lambda obj: obj.uid)
            is_uid = staticmethod(lambda uid: uid == "a" * 32)

        self.addCleanup(setattr, multi, "api", multi.api)
        multi.api = StubAPI
        view = Classic.__new__(Classic)
        sample = view.context = Sample()
        view.allowed = [ViewResults]
        self.assertEqual(view.contents_table(sample, "lab"), "")
        view.allowed = ["View"]
        self.assertNotIn("href", view.contents_table(sample, "lab"))
        view.allowed.append(ViewResults)
        for poc in ("field", "lab"):
            html = view.contents_table(sample, poc)
            self.assertIn("/multi_results?uids=" + sample.uid, html)
            self.assertNotIn("table_", html)
        base = multi.MultiResultsClassicView
        if "contents_table" in vars(base):
            self.addCleanup(setattr, base, "contents_table", vars(base)["contents_table"])
        else:
            self.addCleanup(delattr, base, "contents_table")
        base.contents_table = lambda obj, context, poc: "native-" + poc
        view.allowed.append(ManageAnalysisRequests)
        self.assertEqual(view.contents_table(sample, "lab"), "native-lab")

    def test_multi_results_preserves_submitted_value_and_visibility(self):
        from senaite.trimeta.samplefields.browser import multi_results as multi
        view = multi.TrimetaMultiResults.__new__(multi.TrimetaMultiResults)
        view.request = None
        view.contentFilter = {"UID": ["analysis"]}
        view.columns = {"Pos": "native"}
        rows = [{"Result": "1.75", "formatted_result": "2"},
                {"Result": "2", "formatted_result": "2"},
                {"Result": ""}]

        def items(table):
            self.assertEqual(table.contentFilter, {"UID": ["analysis"],
                                                   "getAncestorsUIDs": ["sample"]})
            table.columns = {"Pos": "other", "R1": "interim"}
            table.dmk = ","
            for row in rows:
                table._folder_item_result(row["Result"], row)
            return rows

        def get_object(table, raw):
            self.assertTrue(raw)
            return Analysis(raw)

        class StubAPI(object):
            @staticmethod
            def get_uid(sample):
                return "sample"

        class StubAnalyses(multi.TrimetaMultiAnalyses):
            def __init__(self, sample, request):
                self.request = request

            folderitems = items

        self.addCleanup(setattr, multi, "api", multi.api)
        self.addCleanup(setattr, multi, "TrimetaMultiAnalyses", multi.TrimetaMultiAnalyses)
        multi.api = StubAPI
        multi.TrimetaMultiAnalyses = StubAnalyses
        StubAnalyses.get_object = get_object
        native = multi.AnalysesView
        if "_folder_item_result" in vars(native):
            self.addCleanup(setattr, native, "_folder_item_result", vars(native)["_folder_item_result"])
        else:
            self.addCleanup(delattr, native, "_folder_item_result")
        native._folder_item_result = lambda *args: None
        result = view.get_sample_folderitems(object())
        self.assertEqual(result, [{"Result": "1.75", "formatted_result": "1,75"},
                                  {"Result": "2", "formatted_result": "2,00"},
                                  {"Result": ""}])
        self.assertEqual(view.contentFilter, {"UID": ["analysis"]})
        self.assertEqual(view.columns, {"Pos": "native", "R1": "interim"})

    def test_actual_regression_and_raw_value_unchanged(self):
        for value, rounded in (("1.1", "1.10"), ("0.3", "0.30"),
                               ("0.09", "0.09"), ("0.0266666666667", "0.03"),
                               ("2.57777777778", "2.58"), ("2.0500", "2.05"),
                               ("0", "0.00"), ("-0.003", "0.00"),
                               ("1.234567890123456789", "1.23"), ("1.200e-12", "0.00")):
            for mark in (".", ","):
                analysis = Analysis(value)
                native = {"Result": value, "formatted_result": "0",
                          "after": {"Result": "<i>warning</i>"},
                          "allow_edit": ["Result"], "Unit": "%"}
                view = self.table(analysis, native, mark)
                item = {}
                view._folder_item_result(object(), item)
                expected = rounded.replace(".", mark)
                self.assertEqual(item["formatted_result"], expected)
                self.assertEqual(item["Result"], value)
                self.assertEqual(analysis.getResult(), value)
                self.assertEqual(item["after"], native["after"])
                self.assertEqual(item["allow_edit"], native["allow_edit"])
                self.assertEqual(item["Unit"], "%")
                self.assertEqual(view.native_calls, 1)
                self.assertEqual(view.read_calls, 1)

    def test_permission_denied_and_missing_results_are_not_read(self):
        for item in ({"Result": "", "before": {"Result": "hidden"}},
                     {"Result": ""}, {"Result": None},
                     {"Result": "", "formatted_result": ""},
                     {"Result": "0.3"}):
            view = self.table(None, item)
            row = {}
            view._folder_item_result(object(), row)
            self.assertEqual(row, item)
            self.assertEqual(view.read_calls, 0)
            self.assertEqual(view.native_calls, 1)

    def test_detection_limits_and_scientific_notation(self):
        for raw, operand, expected in (
            ("0.01", "<", "<0,01"), ("0.01", ">=", ">=0,01"),
            ("<=0.001", "<", "<=0,001"), ("1.20e-12", "", "0,00")):
            view = self.table(Analysis(raw, operand=operand),
                              {"Result": raw, "formatted_result": "native"})
            row = {}
            view._folder_item_result(object(), row)
            self.assertEqual(row["formatted_result"], expected)
            self.assertEqual(row["Result"], raw)

    def test_qualitative_values_and_choices_keep_native_display(self):
        analyses = [Analysis("1", "select"), Analysis("2", "multiselect"),
                    Analysis("Positive", "string"), Analysis("ND"),
                    Analysis("NaN"), Analysis("inf")]
        choice = Analysis("1")
        choice.getResultOptions = lambda: [{"ResultValue": "1", "ResultText": "Conforme"}]
        analyses.append(choice)
        for analysis in analyses:
            native = {"Result": analysis.getResult(), "formatted_result": "Native label"}
            row = {}
            self.table(analysis, native)._folder_item_result(object(), row)
            self.assertEqual(row, native)

    def test_unexpected_error_keeps_native_display(self):
        analysis = Analysis("0.3")
        def broken():
            raise ValueError("test")
        analysis.getResultType = broken
        native = {"Result": "0.3", "formatted_result": "native"}
        row = {}
        self.table(analysis, native)._folder_item_result(object(), row)
        self.assertEqual(row, native)

    def test_all_three_tables_use_the_mixin(self):
        for cls in (TrimetaLabAnalysesTable, TrimetaFieldAnalysesTable,
                    TrimetaQCAnalysesTable):
            self.assertTrue(issubclass(cls, SampleResultPrecisionMixin))


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestSampleResultPrecision)

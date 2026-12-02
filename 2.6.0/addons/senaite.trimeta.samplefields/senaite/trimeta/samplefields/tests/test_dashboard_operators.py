# -*- coding: utf-8 -*-
import unittest
from senaite.trimeta.samplefields.dashboard.results import fetch_results
from senaite.trimeta.samplefields.dashboard.operators import fill_missing_operators
from senaite.trimeta.samplefields.tests.test_dashboard import FakeBrain, FakeCatalog


class TestDashboardOperators(unittest.TestCase):
    columns = {"Vanillin": ["VAN", "ALT"], "PHB": ["PHB"],
               "Moisture": ["TH"], "WaterActivity": ["AW"]}

    def brain(self, keyword, result, name, date=1, state="published", sample="S1"):
        brain = FakeBrain(sample, keyword, result, captured=date)
        brain.name = name
        brain.review_state = state
        return brain

    def fill(self, brains, item=None, reader=None):
        catalog = FakeCatalog(brains)
        selected = {}
        grouped = fetch_results(catalog, ["S1"], ["VAN","ALT","PHB","TH","AW"],
                                selected=selected)
        self.assertEqual(len(catalog.queries), 1)
        if item is None:
            item = {"_trimeta_id": "S1", "HPLCOperator": "",
                    "MoistureOperator": "", "WaterActivityOperator": ""}
        return fill_missing_operators(item, grouped.get("S1", {}), self.columns,
                                      selected, reader or (lambda b: b.name))

    def test_fallback_and_scope(self):
        item = self.fill([self.brain("TH", "71", "Paul"),
                          self.brain("AW", "0.91", "Paul"),
                          self.brain("VAN", "1.7", "Marie"),
                          self.brain("TH", "4", "Other", sample="S2")])
        self.assertEqual((item["HPLCOperator"], item["MoistureOperator"],
                          item["WaterActivityOperator"]), ("Marie", "Paul", "Paul"))

    def test_quality_data_always_wins(self):
        item = {"_trimeta_id": "S1", "MoistureOperator": "AQ operator"}
        def forbidden(brain):
            self.fail("AQ must not be replaced")
        self.assertEqual(self.fill([self.brain("TH", "71", "Paul")], item,
                                   forbidden)["MoistureOperator"], "AQ operator")

    def test_multiple_operators_and_deduplication(self):
        item = self.fill([self.brain("VAN", "2", "Marie"),
                          self.brain("PHB", "0.05", "Paul"),
                          self.brain("PHB", "0.05", "Marie")])
        self.assertEqual(item["HPLCOperator"], "Marie; Paul")

    def test_retest_and_keyword_preference(self):
        item = self.fill([self.brain("TH", "70", "Old"),
                          self.brain("TH", "71", "New", date=2),
                          self.brain("VAN", "2", "Marie"),
                          self.brain("ALT", "3", "Other", date=2)])
        self.assertEqual(item["MoistureOperator"], "New")
        self.assertEqual(item["HPLCOperator"], "Marie")

    def test_conflicting_retests_are_not_attributed(self):
        rows = [self.brain("TH", "70", "Old"), self.brain("TH", "71", "New")]
        for order in (rows, list(reversed(rows))):
            self.assertEqual(self.fill(order)["MoistureOperator"], "")

    def test_no_name_no_result_or_invalid_state(self):
        for rows in ([self.brain("TH", "0", "")],
                     [self.brain("TH", "", "Paul")],
                     [self.brain("TH", "71", "Paul", state="retracted")]):
            self.assertEqual(self.fill(rows)["MoistureOperator"], "")

    def test_zero_result_and_missing_permission(self):
        rows = [self.brain("AW", "0", "Paul")]
        self.assertEqual(self.fill(rows)["WaterActivityOperator"], "Paul")
        self.assertEqual(self.fill(rows, reader=lambda b: "")["WaterActivityOperator"], "")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestDashboardOperators)

# -*- coding: utf-8 -*-
import copy
import unittest

from senaite.trimeta.samplefields.qualitydata.extender import get_section_map
from senaite.trimeta.samplefields.qualitydata.presentation import partition_quality_fields


class TestQualityPresentation(unittest.TestCase):
    def setUp(self):
        self.sections = get_section_map()
        self.names = [name for _sid, _title, names in self.sections
                      for name in names]
        self.config = {
            "prominent_columns": 1, "standard_columns": 3,
            "prominent_fields": ["SampleCode", self.names[0]],
            "standard_fields": list(reversed(self.names)) + ["Origin"],
            "show_standard_fields": True,
            "field_visibility": dict.fromkeys(self.names, True),
        }

    def partition(self, available=None):
        if available is None:
            available = self.names
        return partition_quality_fields(self.config, self.sections, available)

    def flatten(self, result):
        return [name for _sid, _title, names in result["quality_sections"]
                for name in names]

    def test_all_41_fields_once_in_schema_order(self):
        result = self.partition()
        self.assertEqual(len(self.names), 41)
        self.assertEqual(len(result["quality_sections"]), 7)
        self.assertEqual(self.flatten(result), self.names)

    def test_other_fields_and_configuration_are_not_modified(self):
        before = copy.deepcopy(self.config)
        result = self.partition()
        self.assertEqual(result["prominent_fields"], ["SampleCode"])
        self.assertEqual(result["standard_fields"], ["Origin"])
        self.assertEqual(self.config, before)
        self.assertEqual(result["field_visibility"], before["field_visibility"])

    def test_hidden_fields_and_empty_groups_do_not_appear(self):
        available = [name for name in self.names if name != "HPLCBlankCheck"
                     and name not in self.sections[0][2]]
        result = self.partition(available)
        self.assertNotIn("HPLCBlankCheck", self.flatten(result))
        self.assertNotIn("extraction", [sid for sid, _t, _n in result["quality_sections"]])
        self.assertEqual(self.flatten(result), available)

    def test_fields_removed_by_native_configuration_stay_removed(self):
        self.config["standard_fields"].remove("TransmissionDate")
        self.assertNotIn("TransmissionDate", self.flatten(self.partition()))

    def test_zero_columns_stays_hidden(self):
        self.config["standard_columns"] = 0
        self.assertEqual(self.flatten(self.partition()), [self.names[0]])

    def test_no_quality_fields_is_valid(self):
        self.assertEqual(self.partition([])["quality_sections"], [])


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestQualityPresentation)

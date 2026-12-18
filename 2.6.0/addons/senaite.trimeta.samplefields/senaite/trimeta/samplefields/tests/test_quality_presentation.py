# -*- coding: utf-8 -*-
import copy
import io
import os
import unittest

from senaite.trimeta.samplefields.qualitydata.extender import get_section_map, INSTRUMENT_CHECKS
from senaite.trimeta.samplefields.qualitydata.presentation import partition_quality_fields, instrument_rows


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

    def test_warning_reads_only_visible_quality_checks(self):
        from senaite.trimeta.samplefields.qualitydata.presentation import (
            visible_nonconformities)
        values = {"HPLCBlankCheck": "NOK", "BalanceConformity": "OK",
                  "SolventConformity": "NOK"}
        sections = self.partition(list(values) + ["NokRemarks"])["quality_sections"]
        self.assertEqual(visible_nonconformities(
            sections, INSTRUMENT_CHECKS, values.__getitem__),
            ("HPLCBlankCheck", "SolventConformity"))
        values["SolventConformity"] = ""
        values["HPLCBlankCheck"] = "OK"
        self.assertEqual(visible_nonconformities(
            sections, INSTRUMENT_CHECKS, values.__getitem__), ())

    def test_assay_alerts_and_transmission_fields(self):
        from senaite.trimeta.samplefields.qualitydata.presentation import visible_nonconformities
        from senaite.trimeta.samplefields.qualitydata.vocabularies import REPORT_VERSION_VOCAB
        self.assertEqual([key for key, label in REPORT_VERSION_VOCAB],
                         ["", "1", "2", "3", "4", "5"])
        for name in ("C4C5AssayDate", "TransmissionOperator", "TransmittedReportVersion",
                     "AnalysisRemarkType", "AnalysisRemarkDetail"):
            self.assertIn(name, self.names)
        for name in ("C4C5Conformity", "HPLCGeneralCheck"):
            sections = self.partition([name])["quality_sections"]
            self.assertEqual(visible_nonconformities(
                sections, INSTRUMENT_CHECKS, {name: "NOK"}.__getitem__), (name,))

    def test_declared_v5_cannot_be_removed_or_replaced(self):
        from senaite.trimeta.samplefields.qualitydata.fields import TransmittedVersionField

        class Storage(object):
            def get(self, key, obj):
                return getattr(obj, key)

        class Sample(object):
            pass

        field = TransmittedVersionField("TransmittedReportVersion")
        field.getStorage = lambda: Storage()
        sample = Sample()
        self.assertFalse(field.locked(sample, "1"))
        sample.TransmittedReportVersion = "4"
        self.assertFalse(field.locked(sample, "5"))
        sample.TransmittedReportVersion = "5"
        self.assertFalse(field.locked(sample, "5"))
        for value in ("", None, "4", "6"):
            self.assertTrue(field.validate(value, sample))
            self.assertRaises(ValueError, field.set, sample, value)
            self.assertEqual(sample.TransmittedReportVersion, "5")

    def test_all_59_fields_once_in_schema_order(self):
        result = self.partition()
        self.assertEqual(len(self.names), 59)
        self.assertEqual(len(result["quality_sections"]), 8)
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


    def test_quality_uses_native_theme_on_all_form_variants(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(root, "browser", "templates", "sampleheader.pt"),
                     encoding="utf-8") as source:
            template = source.read()
        with io.open(os.path.join(root, "browser", "resources", "quality_sections.js"),
                     encoding="utf-8") as source:
            script = source.read()
        with io.open(os.path.join(root, "browser", "viewlets.py"),
                     encoding="utf-8") as source:
            viewlets = source.read()
        classes = "bg-light text-dark border px-3 py-2"
        self.assertIn('class="trimeta-qa-title ' + classes + '"', template)
        self.assertIn('class="sampleheader-table-label bg-light trimeta-qa-label"', template)
        self.assertEqual(script.count('label ' + classes + '"'), 2)
        self.assertIn("quality_sections.js?v=4", viewlets)
        for color in ("#344b39", "#edf1eb", "#c4cfc0", "#899b80",
                      "#f5f7f4", "#d7ded4"):
            self.assertNotIn(color, template.lower())
            self.assertNotIn(color, script.lower())


    def test_quality_grid_has_three_field_pairs_and_preserves_all_sections(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(root, "browser", "templates", "sampleheader.pt"),
                     encoding="utf-8") as source:
            template = source.read()
        quality = template.split("<!-- Quality assurance:", 1)[1].split("<tal:controls", 1)[0]
        self.assertIn("view.grouper(section[2], 3)", quality)
        self.assertEqual(quality.count('<col class="trimeta-qa-label-column"/>'), 3)
        self.assertEqual(quality.count('<col class="trimeta-qa-field-column"/>'), 3)
        self.assertIn('colspan python:2 * (3 - len(group))', quality)
        self.assertIn('class="table-responsive"', quality)
        self.assertIn('table-layout: fixed', template)
        sections = self.partition()["quality_sections"]
        rows = sum((len(names) + 2) // 3 for _sid, _title, names in sections)
        self.assertEqual(rows, 22)  # grille generique, hors tableau specialise
        instrument_names = next(names for sid, title, names in sections if sid == "instruments")
        checks = instrument_rows(INSTRUMENT_CHECKS, instrument_names)
        self.assertEqual(len(checks), 8)
        self.assertEqual([name for row in checks for name in row[1:]], instrument_names)
        self.assertEqual(len(self.flatten(self.partition())), 59)


    def test_sample_header_labels_are_not_truncated(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(root, "browser", "templates", "sampleheader.pt"),
                     encoding="utf-8") as source:
            template = source.read()
        self.assertNotIn("text-truncate", template)
        self.assertEqual(template.count('trimeta-wrap-label"'), 2)
        self.assertIn("white-space: normal; overflow: visible; text-overflow: clip", template)
        self.assertIn(".trimeta-qa-label > span", template)


    def test_instrument_pairs_preserve_hidden_fields_and_order(self):
        checks = [("Balance", "Balance"), ("Pipette", "Pipettes")]
        visible = ["BalanceConformity", "PipetteCheckDate"]
        self.assertEqual(instrument_rows(checks, visible),
                         [("Balance", None, "BalanceConformity"),
                          ("Pipettes", "PipetteCheckDate", None)])
        self.assertEqual(instrument_rows(checks, []), [])

    def test_specialized_table_and_accessible_label_handling(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(root, "browser", "templates", "sampleheader.pt"),
                     encoding="utf-8") as source:
            template = source.read()
        self.assertIn("section[0] != 'instruments'", template)
        self.assertIn("section[0] == 'instruments'", template)
        self.assertIn("config.get('instrument_rows', [])", template)
        self.assertIn('hidden.className = "sr-only"', template)
        self.assertIn('hidden.appendChild(node)', template)
        self.assertIn('label.getAttribute("for") !== name', template)
        self.assertIn('.formHelp { display: block', template)
        self.assertNotIn("label.remove()", template)


    def test_standard_quality_and_instruments_share_aligned_grid(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with io.open(os.path.join(root, "browser", "templates", "sampleheader.pt"),
                     encoding="utf-8") as source:
            template = source.read()
        standard = template.split("<!-- Standard fields -->", 1)[1].split("<!-- Quality assurance:", 1)[0]
        quality = template.split("<!-- Quality assurance:", 1)[1].split("<tal:controls", 1)[0]
        self.assertIn("if standard_columns == 3 else", standard)
        self.assertIn('tal:condition="python:standard_columns == 3"', standard)
        self.assertEqual(standard.count('<col class="trimeta-qa-label-column"/>'), 3)
        self.assertEqual(standard.count('<col class="trimeta-qa-field-column"/>'), 3)
        self.assertIn("standard_columns == 3 and len(group) < 3", standard)
        self.assertIn("trimeta-qa-table trimeta-grid-three", quality)
        self.assertIn("trimeta-instrument-table trimeta-grid-three", quality)
        self.assertEqual(quality.count('<col class="trimeta-grid-block-column"/>'), 3)
        self.assertIn(".trimeta-grid-three { width: 100%; min-width: 960px; table-layout: fixed; }", template)
        self.assertIn(".trimeta-grid-block-column { width: 33.333333%; }", template)
        self.assertIn(".trimeta-qa-label-column { width: 12%; }", template)
        self.assertIn(".trimeta-qa-field-column { width: 21.333333%; }", template)
        self.assertNotIn("width:40%;", quality)
        self.assertNotIn('tal:attributes="style', standard)
        self.assertIn("table:not(.trimeta-grid-three) .trimeta-wrap-label", template)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestQualityPresentation)

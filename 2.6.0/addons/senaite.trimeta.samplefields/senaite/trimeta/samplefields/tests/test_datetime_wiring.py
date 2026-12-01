# -*- coding: utf-8 -*-
"""C07: raccordement et repli de la localisation, sans ecriture."""
import unittest
from DateTime import DateTime
from bika.lims import browser
from senaite.core.api import dtime
from senaite.core.browser.widgets import datetimewidget
from senaite.trimeta.samplefields.patches import datetime_display_patch as patch


class TestDatetimeWiring(unittest.TestCase):
    def setUp(self):
        original = patch.request_language
        self.addCleanup(setattr, patch, "request_language", original)

    def test_native_entrypoints_are_connected(self):
        self.assertTrue(getattr(dtime.to_localized_time, "_trimeta_c07", False))
        self.assertIs(browser.ulocalized_time, dtime.to_localized_time)
        self.assertIs(datetimewidget.ut, dtime.to_localized_time)

    def test_same_timestamp_in_both_languages(self):
        timestamp = DateTime("2026/12/01 10:21:00 UTC")
        original = timestamp.timeTime()
        for language, expected in (
            ("fr", "01/12/2026 13:21"),
            ("en", "2026-12-01 01:21 PM"),
        ):
            patch.request_language = lambda request: language
            self.assertEqual(dtime.to_localized_time(
                timestamp, long_format=True, request=object()), expected)
        self.assertEqual(timestamp.timeTime(), original)

    def test_native_fallback_for_other_sites_or_languages(self):
        sentinel = object()
        def native(*args):
            return sentinel
        localizer = patch.make_localizer(native)
        patch.request_language = lambda request: None
        self.assertIs(localizer(DateTime(), True, request=object()), sentinel)

    def test_no_ambiguous_text_reparsing(self):
        sentinel = object()
        patch.request_language = lambda request: "fr"
        localizer = patch.make_localizer(lambda *args: sentinel)
        self.assertIs(localizer("01/12/2026 08:00", True, request=object()),
                      sentinel)


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestDatetimeWiring)

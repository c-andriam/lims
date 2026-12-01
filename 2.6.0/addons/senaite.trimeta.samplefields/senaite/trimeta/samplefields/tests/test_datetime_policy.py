# -*- coding: utf-8 -*-
import unittest
from datetime import date, datetime
import pytz
from senaite.trimeta.samplefields.datetime_policy import (
    format_lab_datetime, LAB_ZONE)


class ZopeDateDouble(object):
    def __init__(self, value, naive=False):
        self.value = value
        self.naive = naive

    def timezoneNaive(self):
        return self.naive

    def timeTime(self):
        return (self.value - datetime(1970, 1, 1)).total_seconds()

    def parts(self):
        return self.value.timetuple()[:6]

    def strftime(self, fmt):
        raise AssertionError("Do not use Zope DateTime.strftime")


class TestDatetimePolicy(unittest.TestCase):
    def test_all_hours_and_minutes_in_both_languages(self):
        for hour in range(24):
            for minute in (0, 1, 21, 59):
                dt = datetime(2026, 12, 1, hour, minute)
                fr = "01/12/2026 %02d:%02d" % (hour, minute)
                en = "2026-12-01 %02d:%02d %s" % (
                    hour % 12 or 12, minute, "AM" if hour < 12 else "PM")
                self.assertEqual(format_lab_datetime(dt, "fr"), fr)
                self.assertEqual(format_lab_datetime(dt, "en"), en)

    def test_timezone_and_day_rollover(self):
        utc = pytz.UTC.localize(datetime(2026, 12, 1, 21, 23))
        self.assertEqual(format_lab_datetime(utc, "fr"), "02/12/2026 00:23")
        self.assertEqual(format_lab_datetime(utc, "en"), "2026-12-02 12:23 AM")
        lab = utc.astimezone(pytz.timezone(LAB_ZONE))
        self.assertEqual(format_lab_datetime(lab, "en"), "2026-12-02 12:23 AM")
        self.assertEqual(utc.hour, 21)

    def test_zope_date_uses_epoch_and_naive_wall_time(self):
        utc = ZopeDateDouble(datetime(2026, 12, 1, 10, 21))
        self.assertEqual(format_lab_datetime(utc, "fr"), "01/12/2026 13:21")
        self.assertEqual(format_lab_datetime(utc, "en"), "2026-12-01 01:21 PM")
        naive = ZopeDateDouble(datetime(2026, 12, 1, 8), True)
        self.assertEqual(format_lab_datetime(naive, "fr"), "01/12/2026 08:00")

    def test_date_only_and_time_only(self):
        dt = datetime(2026, 12, 1, 13, 21)
        self.assertEqual(format_lab_datetime(dt, "en-US", False), "2026-12-01")
        self.assertEqual(format_lab_datetime(dt, "fr-FR", time_only=True), "13:21")
        self.assertEqual(format_lab_datetime(dt, "en_GB", time_only=True), "01:21 PM")
        self.assertEqual(format_lab_datetime(date(2026, 12, 1), "fr", False),
                         "01/12/2026")

    def test_missing_and_ambiguous_values(self):
        for value in (None, ""):
            self.assertEqual(format_lab_datetime(value, "fr"), "")
        with self.assertRaises(TypeError):
            format_lab_datetime("01/12/2026 08:00", "fr")


def test_suite():
    return unittest.defaultTestLoader.loadTestsFromTestCase(TestDatetimePolicy)

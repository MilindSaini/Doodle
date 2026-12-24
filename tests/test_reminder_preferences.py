from datetime import datetime
from zoneinfo import ZoneInfo
from types import SimpleNamespace
import unittest

from companion.reminder_preferences import (
    Preferences, DEFAULT, KEY, read_preferences, apply_preferences, reset_preferences)


class ReminderPolicy(unittest.TestCase):
    def test_equal_to_previous_thresholds(self):
        for kind in ('away', 'return'):
            self.assertEqual(DEFAULT.threshold_ms(kind), 600_000)
            self.assertEqual(DEFAULT.threshold_ms(kind, quick=True), 15_000)

    def test_independent_delays(self):
        p = Preferences(20, 45)
        self.assertEqual(p.threshold_ms('return'), 1_200_000)
        self.assertEqual(p.threshold_ms('away'), 2_700_000)
        self.assertEqual(p.threshold_ms('away', quick=True), 15_000)
        self.assertEqual(p.threshold_ms('away'), 2_700_000)

    def test_invalid_profile(self):
        for invalid in ('auto', None, False):
            with self.assertRaises(ValueError):
                DEFAULT.threshold_ms(invalid)
        with self.assertRaises(ValueError):
            DEFAULT.threshold_ms('away', quick=1)

    def test_disabled(self):
        self.assertFalse(DEFAULT.is_quiet(datetime(2026,12,24,23,50)))

    def test_full_day_boundaries(self):
        for start,end in [(100, 101), (0, 120), (1380, 0), (560, 720), (1320, 420)]:
            schedule = Preferences(quiet=True, start=start, end=end)
            for m in range(1440):
                clock = datetime(2026,12,24,m//60,m%60,59)
                expected = start<=m<end if start<end else m>=start or m<end
                self.assertEqual(schedule.is_quiet(clock),expected,(start,end,m))

    def test_dst_repeated_hour(self):
        p = Preferences(quiet=True, start=60, end=120)
        for fold in (0,1):
            self.assertTrue(p.is_quiet(datetime(2026,11,1,1,30,fold=fold,
                                               tzinfo=ZoneInfo('America/New_York'))))

    def test_local_zone(self):
        p = Preferences(quiet=True)
        stamp = datetime(2026,12,24,18,0,tzinfo=ZoneInfo('UTC'))
        self.assertTrue(p.is_quiet(stamp.astimezone(ZoneInfo('Asia/Kolkata'))))
        self.assertFalse(p.is_quiet(stamp))

    def test_bad_bounds(self):
        for params in (dict(quiet=True,start=120,end=120), dict(start=-1), dict(end=1440),
                       dict(start=True), dict(end=0.5), dict(quiet=1), dict(return_minutes=5),
                       dict(away_minutes=True), dict(away_minutes=10.0),dict(away_minutes=999)):
            with self.assertRaises(ValueError):
                Preferences(**params)

    def test_old_schema(self):
        legacy = SimpleNamespace(props=SimpleNamespace(
            settings_schema=SimpleNamespace(has_key=lambda key:False)))
        self.assertEqual(read_preferences(legacy),DEFAULT)

    def test_unavailable_is_distinct(self):
        self.assertIsNone(read_preferences(None))
        self.assertIsNone(read_preferences(object()))

    def test_all_minute_inputs_round_trip(self):
        from companion.reminder_preferences import format_time, parse_time
        for minute in range(1440):
            self.assertEqual(parse_time(format_time(minute)), minute)
        for text in ('', '1:01', '24:00', '12:60', '00:00 ', None, '22-01', '-1:33', 'aa:22'):
            with self.assertRaises(ValueError):
                parse_time(text)

    def test_longer_is_bounded_and_one_kind_only(self):
        from companion.reminder_preferences import DELAYS
        for current, following in zip(DELAYS, DELAYS[1:]):
            p = Preferences(current,current,True,10,52)
            self.assertEqual(p.longer('away'),Preferences(current,following,True,10,52))
            self.assertEqual(p.longer('return'),Preferences(following,current,True,10,52))
        self.assertIsNone(Preferences(60,60).longer('away'))
        self.assertIsNone(Preferences(60,60).longer('return'))

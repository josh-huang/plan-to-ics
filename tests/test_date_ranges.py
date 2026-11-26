"""Validation and serialization of event and recurrence date ranges."""

import json
import subprocess
import sys
import unittest

from plan_to_ics.generate import IcsError, build_calendar


class DateRangeTests(unittest.TestCase):
    def calendar(self, start, **fields):
        return {"events": [{"summary": "Meeting", "start": start, **fields}]}

    def test_timed_event_rejects_date_only_end(self):
        data = self.calendar("2026-11-13T09:00", end="2026-11-14")
        with self.assertRaisesRegex(IcsError, "timed 'end' must be a datetime"):
            build_calendar(data)

    def test_timed_event_can_end_the_next_day(self):
        data = self.calendar("2026-11-13T23:45", end="2026-11-14T00:15")
        self.assertIn("DTEND:20261114T001500\r\n", build_calendar(data))

    def test_non_string_end_is_a_cli_validation_error(self):
        for start in ("2026-11-13", "2026-11-13T09:00"):
            with self.subTest(start=start):
                data = self.calendar(start, end=20261114)
                result = subprocess.run(
                    [sys.executable, "-m", "plan_to_ics"],
                    input=json.dumps(data),
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, "")
                self.assertIn("'end' must be a date or datetime string", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_all_day_recurrence_rejects_datetime_until(self):
        data = self.calendar(
            "2026-11-13", recurrence={"freq": "DAILY", "until": "2026-11-16T09:00"}
        )
        with self.assertRaisesRegex(IcsError, "'until' must be a YYYY-MM-DD date"):
            build_calendar(data)

    def test_recurrence_rejects_until_before_start_date(self):
        recurrence = {"freq": "DAILY", "until": "2026-11-12"}
        calendars = (
            self.calendar("2026-11-13", recurrence=recurrence),
            self.calendar(
                "2026-11-13T09:00", end="2026-11-13T10:00",
                timezone="Asia/Singapore", recurrence=recurrence,
            ),
        )
        for data in calendars:
            with self.subTest(data=data):
                with self.assertRaisesRegex(IcsError, "'until' must be on or after"):
                    build_calendar(data)

    def test_until_on_start_date_is_inclusive(self):
        recurrence = {"freq": "DAILY", "until": "2026-11-13"}
        all_day = self.calendar("2026-11-13", recurrence=recurrence)
        timed = self.calendar(
            "2026-11-13T00:30", end="2026-11-13T01:30",
            timezone="Asia/Singapore", recurrence=recurrence,
        )
        self.assertIn("RRULE:FREQ=DAILY;UNTIL=20261113\r\n", build_calendar(all_day))
        self.assertIn("RRULE:FREQ=DAILY;UNTIL=20261112T163000Z\r\n", build_calendar(timed))

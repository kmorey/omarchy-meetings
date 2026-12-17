import importlib.machinery
import importlib.util
import os
import unittest
from datetime import date
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
os.environ["MEETINGS_CONFIG"] = str(ROOT / "tests" / "missing-config.json")

loader = importlib.machinery.SourceFileLoader(
    "meetings_widget_google", str(ROOT / "bin" / "meetings-widget"))
spec = importlib.util.spec_from_loader(loader.name, loader)
widget = importlib.util.module_from_spec(spec)
loader.exec_module(widget)


class GoogleCalendarTests(unittest.TestCase):
    def test_carriage_returns_inside_description_do_not_drop_event(self):
        output = (
            "start_date\tstart_time\tend_date\tend_time\ttitle\tdescription\tcalendar\n"
            "2026-09-02\t12:00\t2026-09-02\t13:00\t"
            "Partner sync\t"
            "Microsoft Teams meeting\r\\nJoin: https://teams.microsoft.com/example\t"
            "Work\n"
        )

        with mock.patch.object(widget, "run_capped", return_value=output):
            rows = widget.parse_google_rows(date(2026, 9, 2), date(2026, 9, 2))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["calendar"], "Work")
        self.assertEqual(rows[0]["title"], "Partner sync")
        self.assertEqual(
            rows[0]["description"],
            "Microsoft Teams meeting\r\\nJoin: https://teams.microsoft.com/example",
        )
        day = widget.build_day(rows, date(2026, 9, 2))
        self.assertEqual(
            [event["title"] for event in day["events"]],
            ["Partner sync"],
        )

    def test_crlf_record_endings_are_accepted(self):
        output = (
            "start_date\tstart_time\tend_date\tend_time\ttitle\tcalendar\r\n"
            "2026-09-02\t12:00\t2026-09-02\t13:00\tReview\tWork\r\n"
        )

        with mock.patch.object(widget, "run_capped", return_value=output):
            rows = widget.parse_google_rows(date(2026, 9, 2), date(2026, 9, 2))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["calendar"], "Work")

    def test_lf_records_preserve_carriage_return_in_final_field(self):
        output = (
            "start_date\tstart_time\tend_date\tend_time\ttitle\tcalendar\tdescription\n"
            "2026-09-02\t12:00\t2026-09-02\t13:00\tReview\tWork\tNotes\r\n"
        )

        with mock.patch.object(widget, "run_capped", return_value=output):
            rows = widget.parse_google_rows(date(2026, 9, 2), date(2026, 9, 2))

        self.assertEqual(rows[0]["description"], "Notes\r")

    def test_only_selected_calendars_are_queried(self):
        output = (
            "start_date\tstart_time\tend_date\tend_time\ttitle\tcalendar\n"
            "2026-09-02\t12:00\t2026-09-02\t13:00\tReview\tWork\n"
        )

        def selected_calendar_query(command):
            selected = [
                command[index + 1]
                for index, argument in enumerate(command)
                if argument == "--calendar"
            ]
            return output if selected == ["Work"] else None

        with (
            mock.patch.object(widget, "VISIBLE", ["Work"]),
            mock.patch.object(widget, "run_capped", side_effect=selected_calendar_query),
        ):
            rows = widget.parse_google_rows(date(2026, 9, 2), date(2026, 9, 2))

        self.assertEqual([row["title"] for row in rows], ["Review"])

    def test_falls_back_without_email_detail_when_details_all_fails(self):
        output = (
            "start_date\tstart_time\tend_date\tend_time\ttitle\tcalendar\n"
            "2026-09-02\t12:00\t2026-09-02\t13:00\tReview\tWork\n"
        )
        calls = []

        def fail_on_details_all(command):
            calls.append(command)
            if "all" in command:
                return None
            return output

        with mock.patch.object(widget, "run_capped", side_effect=fail_on_details_all):
            rows = widget.parse_google_rows(date(2026, 9, 2), date(2026, 9, 2))

        self.assertEqual(len(calls), 2)
        self.assertIn("all", calls[0])
        self.assertNotIn("email", calls[1])
        self.assertEqual([row["title"] for row in rows], ["Review"])


if __name__ == "__main__":
    unittest.main()

"""Seam: `with_dates(schedule, holidays, today)`, `load_holidays(reference)` and the page's `/api/schedule`."""

import re
from datetime import date

import pytest
from click.testing import CliRunner
from pytest import param

from rp_schema.cli import cli
from rp_schema.planner import PlanError
from rp_schema.schedule_dates import load_holidays, with_dates
from tests.conftest import REFERENCE

HOLIDAYS = {date(2026, 12, 25): "Christmas Day", date(2027, 1, 1): "New Year's Day"}


def dated(spans, today, holidays=HOLIDAYS):
    """`with_dates` over bars with these start and end working days."""
    bars = [{"id": str(i), "start": start, "end": end} for i, (start, end) in enumerate(spans)]
    return with_dates({"total": max(e for _, e in spans), "bars": bars}, holidays, today)


MALFORMED = [
    param("holidays: [", "holidays.yaml: cannot read", id="unparsable"),
    param("- 2026-12-25", "holidays.yaml: not a mapping", id="list"),
    param("days: []", "holidays.yaml: holidays must be a list", id="no-holidays-key"),
    param("holidays:", "holidays.yaml: holidays must be a list", id="holidays-null"),
    param("holidays: 2026-12-25", "holidays.yaml: holidays must be a list", id="holidays-scalar"),
    param(
        "holidays: [2026-12-25]",
        "holidays.yaml: holidays[0]: must have a date (YYYY-MM-DD) and a name",
        id="entry-not-a-mapping",
    ),
    param("holidays: [{date: 2026-12-25}]", "holidays[0]: must have", id="no-name"),
    param("holidays: [{date: 2026-12-25, name: ''}]", "holidays[0]: must have", id="empty-name"),
    param("holidays: [{date: 2026-12-25, name: [x]}]", "holidays[0]: must have", id="list-name"),
    param("holidays: [{date: Christmas, name: x}]", "holidays[0]: must have", id="date-not-a-date"),
    param("holidays: [{date: 2026-12-25 10:00:00, name: x}]", "holidays[0]: must have", id="datetime"),
    param("holidays: [{date: 2026-02-30, name: x}]", "holidays.yaml: cannot read", id="impossible-date"),
    param(
        "holidays: [{date: 2026-12-25, name: x}, {date: 2026-12-25, name: y}]",
        "holidays[1]: 2026-12-25 is listed twice",
        id="duplicate-date",
    ),
]


@pytest.fixture
def broken(root):
    """Break the holidays under `root`."""
    return lambda: (root / "reference" / "holidays.yaml").write_text("holidays: 3", encoding="utf-8")


class TestDates:
    @pytest.mark.parametrize(
        ("span", "expected"),
        [
            param((0, 1), ("2026-12-28T00:00", "2026-12-29T00:00"), id="first-day"),
            param((0, 0.5), ("2026-12-28T00:00", "2026-12-28T12:00"), id="half-day"),
            param((0.5, 2), ("2026-12-28T12:00", "2026-12-30T00:00"), id="starts-midday"),
            param(
                (2, 4), ("2026-12-30T00:00", "2027-01-01T00:00"), id="ends-on-holiday"
            ),  # ends Thursday night, not after the holiday weekend
            param(
                (3, 5), ("2026-12-31T00:00", "2027-01-05T00:00"), id="spans-new-year"
            ),  # stretches across the holiday and the weekend
            param(
                (4, 4.5), ("2027-01-04T00:00", "2027-01-04T12:00"), id="half-day-after-weekend"
            ),  # starts after them
            param(
                (4, 9), ("2027-01-04T00:00", "2027-01-09T00:00"), id="full-week"
            ),  # ends Friday night, not after the weekend
        ],
    )
    def test_a_bar_covers_its_working_days_and_skips_weekends_and_holidays(self, span, expected):
        """Christmas Eve 2026 is a Thursday, so day 0 is Monday the 28th."""
        bar = dated([span], date(2026, 12, 24))["bars"][0]

        assert (bar["start_date"], bar["end_date"]) == expected

    @pytest.mark.parametrize(
        ("today", "day_0"),
        [
            param(date(2027, 1, 5), "2027-01-06", id="tuesday"),
            param(date(2027, 1, 8), "2027-01-11", id="friday"),  # a Friday
            param(date(2027, 1, 9), "2027-01-11", id="saturday"),  # a Saturday
            param(date(2026, 12, 31), "2027-01-04", id="new-years-eve"),  # the day before a holiday and a weekend
        ],
    )
    def test_day_0_is_the_first_business_day_after_today(self, today, day_0):
        """Today itself is never day 0."""
        assert dated([(0, 1)], today)["workdays"][0] == day_0

    def test_the_working_days_reach_well_past_the_end_so_the_last_bar_can_be_lengthened(self):
        """The page counts a resized bar's days from this list."""
        result = dated([(0, 3)], date(2026, 12, 24))

        assert result["workdays"][:5] == ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31", "2027-01-04"]
        assert len(result["workdays"]) > 200
        assert result["holidays"] == {"2026-12-25": "Christmas Day", "2027-01-01": "New Year's Day"}

    def test_a_schedule_too_long_for_a_calendar_is_a_plan_error(self):
        """A mistyped duration is refused, not a traceback."""
        with pytest.raises(PlanError, match="too long"):
            dated([(0, 9_999_999)], date(2026, 12, 24))

    def test_the_committed_holidays_load(self):
        """US federal holidays on the weekday they are observed."""
        holidays = load_holidays(REFERENCE)

        assert holidays[date(2026, 12, 25)] == "Christmas Day"
        assert holidays[date(2027, 7, 5)] == "Independence Day (observed)"  # July 4 is a Sunday
        assert all(day.weekday() < 5 for day in holidays)

    def test_an_empty_holiday_list_is_valid(self, tmp_path):
        """Only weekends are skipped then."""
        (tmp_path / "holidays.yaml").write_text("holidays: []\n", encoding="utf-8")

        assert load_holidays(tmp_path) == {}


class TestMalformedHolidays:
    @pytest.mark.parametrize(("text", "message"), MALFORMED)
    def test_malformed_holidays_are_a_plan_error(self, tmp_path, text, message):
        """Every wrong shape names the file and the entry."""
        (tmp_path / "holidays.yaml").write_text(text, encoding="utf-8")

        with pytest.raises(PlanError, match=re.escape(message)):
            load_holidays(tmp_path)

    def test_the_schedule_and_a_preview_carry_dates(self, call):
        """The page needs no calendar rules of its own."""
        _, doc = call("schedule")

        _, preview = call("preview", {"version": doc["version"], "edits": {}})

        for d in (doc, preview):
            assert d["bars"][0]["start_date"] == f"{d['workdays'][0]}T00:00"
            assert d["holidays"]["2026-12-25"] == "Christmas Day"

    def test_malformed_holidays_stop_the_command(self, root, broken):
        """The page would have nothing to show."""
        broken()

        result = CliRunner().invoke(cli, ["schedule", "--root", str(root), "--port", "0"])

        assert result.exit_code == 1
        assert "holidays.yaml" in result.output and "Traceback" not in result.output

    def test_malformed_holidays_are_a_readable_error_on_the_page(self, call, broken):
        """The file may break while the page is open."""
        broken()

        status, body = call("schedule")

        assert status == 500 and "holidays.yaml" in body["error"]

    def test_malformed_holidays_refuse_a_save_and_write_nothing(self, call, root, broken):
        """Saving first and failing to redraw would look like a failed save."""
        _, doc = call("schedule")
        before = (root / "reference" / "tasks.yaml").read_bytes()
        broken()

        status, body = call("save", {"version": doc["version"], "edits": {"tla_access": {"duration_days": 13}}})

        assert status == 422 and "holidays.yaml" in body["error"]
        assert (root / "reference" / "tasks.yaml").read_bytes() == before


class TestDurations:
    def test_a_duration_too_long_for_a_calendar_is_refused_before_it_is_saved(self, call, root):
        """Saving it would leave a page that cannot load."""
        _, doc = call("schedule")
        before = (root / "reference" / "tasks.yaml").read_bytes()

        status, body = call("save", {"version": doc["version"], "edits": {"tla_access": {"duration_days": 9_999_999}}})

        assert status == 422 and "too long" in body["error"]
        assert (root / "reference" / "tasks.yaml").read_bytes() == before

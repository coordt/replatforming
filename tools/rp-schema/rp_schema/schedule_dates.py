"""Calendar dates for the schedule chart: which days are working days, and when each bar starts and ends.

`schedule` computes in working days; this maps them to dates for the page, which holds no calendar rules itself.
"""

from datetime import date, datetime, timedelta
from math import ceil
from typing import TYPE_CHECKING

from .planner import PlanError, read_yaml

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

SPARE_DAYS = 260  # working days listed past the end, about a year, so the page can lengthen the last bar
SATURDAY = 5


def load_holidays(reference: Path) -> dict[date, str]:
    """`holidays.yaml`'s names by date; PlanError on anything but a list of `{date, name}` with distinct dates."""
    entries = read_yaml(reference / "holidays.yaml", "holidays.yaml").get("holidays")
    if not isinstance(entries, list):
        raise PlanError("holidays.yaml: holidays must be a list")
    out: dict[date, str] = {}
    for i, entry in enumerate(entries):
        day, name = (entry.get("date"), entry.get("name")) if isinstance(entry, dict) else (None, None)
        # a datetime is a date too, but would never equal one
        if not isinstance(day, date) or isinstance(day, datetime) or not isinstance(name, str) or not name:
            raise PlanError(f"holidays.yaml: holidays[{i}]: must have a date (YYYY-MM-DD) and a name")
        if day in out:
            raise PlanError(f"holidays.yaml: holidays[{i}]: {day} is listed twice")
        out[day] = name
    return out


def _workdays(count: int, holidays: Mapping[date, str], today: date) -> list[date]:
    """The first `count` days after `today` that are neither weekend nor holiday."""
    days: list[date] = []
    day = today
    try:
        while len(days) < count:
            day += timedelta(days=1)
            if day.weekday() < SATURDAY and day not in holidays:
                days.append(day)
    except OverflowError:
        raise PlanError("the schedule is too long to show on a calendar") from None
    return days


def with_dates(result: dict, holidays: Mapping[date, str], today: date) -> dict:
    """`schedule`'s result with each bar's `start_date` and `end_date`, the `workdays` from day 0, and the `holidays`.

    Day 0 is the first business day after `today`. Times are local and without an offset: midnight, or noon
    for a half day. A bar that ends with a whole day ends at that day's midnight, before any weekend that follows.
    """
    days = _workdays(ceil(result["total"]) + SPARE_DAYS, holidays, today)

    def start(t: float) -> str:
        return f"{days[int(t)]}T{'12' if t % 1 else '00'}:00"

    def end(t: float) -> str:
        return start(t) if t % 1 else f"{days[int(t) - 1] + timedelta(days=1)}T00:00"

    return result | {
        "bars": [b | {"start_date": start(b["start"]), "end_date": end(b["end"])} for b in result["bars"]],
        "workdays": [str(d) for d in days],
        "holidays": {str(d): name for d, name in sorted(holidays.items())},
    }

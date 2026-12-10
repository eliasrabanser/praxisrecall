"""Unit tests of the schedule in the medication plan (US-26, GR-37)."""

import pytest

from praxisrecall.domain.medication_plan import PlanSchedule, plan_schedule


@pytest.mark.parametrize(
    ("schedule", "expected"),
    [
        ("1-0-1", PlanSchedule("1", "0", "1", "0", "", False)),
        ("1-0-1-0", PlanSchedule("1", "0", "1", "0", "", False)),
        ("0-0-0-1", PlanSchedule("0", "0", "0", "1", "", False)),
        ("  1 - 0 - 0  ", PlanSchedule("1", "0", "0", "0", "", False)),
        ("½-0-½", PlanSchedule("½", "0", "½", "0", "", False)),
        ("0,5-0-1", PlanSchedule("0,5", "0", "1", "0", "", False)),
        ("1/2-0-1/2-0", PlanSchedule("1/2", "0", "1/2", "0", "", False)),
        (
            "1-0-0, nüchtern",
            PlanSchedule("1", "0", "0", "0", "nüchtern", False),
        ),
        (
            "1-0-1 nach dem Essen",
            PlanSchedule("1", "0", "1", "0", "nach dem Essen", False),
        ),
        (
            "2-0-0-0; mit viel Wasser",
            PlanSchedule("2", "0", "0", "0", "mit viel Wasser", False),
        ),
    ],
)
def test_amounts_are_spread_over_the_times_of_day(schedule, expected):
    """GR-37: three amounts leave the night at 0, a hint follows."""
    assert plan_schedule(schedule) == expected


@pytest.mark.parametrize(
    ("schedule", "as_needed"),
    [
        ("bei Bedarf", True),
        ("Bei Bedarf, höchstens 3x täglich", True),
        ("2x täglich", False),
        ("1-0-1-0-1", False),
        ("1-0", False),
        ("morgens 1", False),
    ],
)
def test_other_schedules_stay_hints(schedule, as_needed):
    """GR-37: text stays unchanged; "bei Bedarf" marks its section."""
    result = plan_schedule(schedule)
    assert (result.morning, result.noon, result.evening, result.night) == (
        "",
        "",
        "",
        "",
    )
    assert result.note == schedule
    assert result.as_needed is as_needed

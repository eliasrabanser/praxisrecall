"""
Medication plan for the person to take home (US-26).

The plan lists the current medication in the manner of the nationwide
medication plan, to which persons taking at least three prescribed
medicines are entitled (§ 31a Abs. 1 SGB V). A schedule of three or four
amounts separated by hyphens is spread over morning, noon, evening and
night; text after it becomes a hint. A schedule that begins with
"bei Bedarf" marks medication taken as needed, which the plan lists in a
section of its own (GR-37, Ä-35).
"""

import re
from dataclasses import dataclass

#: One amount of a schedule, e.g. 1, 0, 2, 0,5, 1/2 or ½.
_AMOUNT = r"\d+(?:[.,]\d+)?|\d+/\d+|[½¼¾]"
#: Three or four amounts, optionally followed by a hint.
_SCHEDULE = re.compile(
    rf"^({_AMOUNT})\s*-\s*({_AMOUNT})\s*-\s*({_AMOUNT})"
    rf"(?:\s*-\s*({_AMOUNT}))?(?:(?:\s*[,;]\s*|\s+)(.+))?$"
)
#: Beginning of a schedule for medication taken as needed.
AS_NEEDED = "bei bedarf"


@dataclass(frozen=True)
class PlanSchedule:
    """
    Schedule of a medication as shown in the plan (GR-37).

    attributes:
    - morning, noon, evening, night: amounts per time of day, or "" if
      the schedule names no times of day
    - note: hint that does not belong to the times of day
    - as_needed: True if the medication is taken as needed
    """

    morning: str
    noon: str
    evening: str
    night: str
    note: str
    as_needed: bool


def plan_schedule(schedule: str) -> PlanSchedule:
    """
    Spread a schedule over the times of day of the plan (GR-37).

    Three amounts stand for morning, noon and evening, so the night
    receives 0. Any other text stays unchanged as hint.

    input arguments:
    - schedule: schedule as documented, e.g. "1-0-1" or "bei Bedarf"
    dependencies:
    - none
    output arguments:
    Schedule of the plan (PlanSchedule)
    """
    text = schedule.strip()
    match = _SCHEDULE.match(text)
    if match is None:
        return PlanSchedule(
            "", "", "", "", text, text.casefold().startswith(AS_NEEDED)
        )
    morning, noon, evening, night, note = match.groups()
    return PlanSchedule(
        morning, noon, evening, night or "0", (note or "").strip(), False
    )

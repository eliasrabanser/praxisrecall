"""
Rules for the risk factors of the medical record (US-24, Ä-37).

Smoking is recorded in cigarettes per day, alcohol in standard glasses
per week, each with the beginning since which the amount applies. The
beginning is a year, a month or a day, because persons often remember
it only roughly; it is kept as an ISO 8601 date of that precision, e.g.
"2005", "2020-03" or "2024-06-12" (AE-39). An entry applies from its
beginning to the beginning of the next entry of the same kind (GR-38).
The amount 0 without a beginning documents that the person never
smoked or never drank alcohol. Pack years are derived from the course
and never stored (GR-39).
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from praxisrecall.domain.patients import MSG_FUTURE_DATE, MSG_REQUIRED


class RiskKind(StrEnum):
    """Kind of a risk factor (enumeration Risikofaktorart, Ä-37)."""

    SMOKING = "smoking"
    ALCOHOL = "alcohol"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return {RiskKind.SMOKING: "Rauchen", RiskKind.ALCOHOL: "Alkohol"}[self]

    @property
    def slug(self) -> str:
        """Return the part of the address that names the kind."""
        return {RiskKind.SMOKING: "rauchen", RiskKind.ALCOHOL: "alkohol"}[self]

    @property
    def unit(self) -> str:
        """Return the unit of the amount, e.g. "Zigaretten pro Tag"."""
        return {
            RiskKind.SMOKING: "Zigaretten pro Tag",
            RiskKind.ALCOHOL: "Standardgläser pro Woche",
        }[self]

    @property
    def limit(self) -> int:
        """Return the highest plausible amount (table 6, Ä-37)."""
        return {RiskKind.SMOKING: 100, RiskKind.ALCOHOL: 200}[self]

    def quantity(self, amount: int) -> str:
        """
        Name an amount with its unit, in the singular for one.

        input arguments:
        - amount: amount of the entry
        dependencies:
        - none
        output arguments:
        Text such as "10 Zigaretten pro Tag" or "1 Standardglas pro Woche"
        """
        if amount != 1:
            return f"{amount} {self.unit}"
        return {
            RiskKind.SMOKING: "1 Zigarette pro Tag",
            RiskKind.ALCOHOL: "1 Standardglas pro Woche",
        }[self]

    @property
    def none_text(self) -> str:
        """Return the text of the amount 0 within the course."""
        return {
            RiskKind.SMOKING: "nicht geraucht",
            RiskKind.ALCOHOL: "kein Alkohol",
        }[self]

    @property
    def never_text(self) -> str:
        """Return the status of a person who never smoked or drank."""
        return {
            RiskKind.SMOKING: "nie geraucht",
            RiskKind.ALCOHOL: "trinkt keinen Alkohol",
        }[self]

    @property
    def stopped_text(self) -> str:
        """Return the status before the beginning of the amount 0."""
        return {
            RiskKind.SMOKING: "rauchfrei seit",
            RiskKind.ALCOHOL: "kein Alkohol seit",
        }[self]


#: Cigarettes of one pack in the definition of pack years (GR-39).
CIGARETTES_PER_PACK = 20
#: Average length of a year in days, for pack years (GR-39).
DAYS_PER_YEAR = Decimal("365.25")

MSG_SINCE = (
    "Bitte ein Jahr (JJJJ), einen Monat (MM.JJJJ) oder ein Datum "
    "(TT.MM.JJJJ) eingeben."
)
MSG_SINCE_REQUIRED = "Bitte angeben, seit wann; ein geschätztes Jahr genügt."
MSG_BEFORE_BIRTH = "Das Datum darf nicht vor der Geburt liegen."
MSG_SINCE_TAKEN = (
    "Für diesen Beginn gibt es bereits eine Angabe. Bitte diese bearbeiten."
)
MSG_NEVER_TAKEN = (
    "Eine Angabe ohne Beginn gibt es bereits. Bitte diese bearbeiten."
)

_YEAR = re.compile(r"(\d{4})")
_MONTH = re.compile(r"(\d{1,2})\.(\d{4})")
_DAY = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})")
_ISO_YEAR = re.compile(r"\d{4}")
_ISO_MONTH = re.compile(r"(\d{4})-(\d{2})")
_AMOUNT = re.compile(r"\d{1,3}")


def range_message(limit: int) -> str:
    """
    Compose the message for an amount outside its limits (table 6).

    input arguments:
    - limit: highest permitted amount
    dependencies:
    - none
    output arguments:
    German message (str)
    """
    return f"Bitte einen Wert zwischen 0 und {limit} eingeben."


def parse_since(text: str) -> str | None:
    """
    Read a beginning given as year, month or day.

    input arguments:
    - text: beginning as entered, "JJJJ", "MM.JJJJ" or "TT.MM.JJJJ"
    dependencies:
    - none
    output arguments:
    The beginning in ISO 8601 of the entered precision ("2005",
    "2020-03" or "2024-06-12"), or None if the text is none of them
    """
    stripped = text.strip()
    if _YEAR.fullmatch(stripped):
        return stripped if int(stripped) >= 1 else None
    month = _MONTH.fullmatch(stripped)
    if month is not None:
        number, year = int(month.group(1)), int(month.group(2))
        if 1 <= number <= 12 and year >= 1:
            return f"{year:04d}-{number:02d}"
        return None
    day = _DAY.fullmatch(stripped)
    if day is None:
        return None
    try:
        return date(
            int(day.group(3)), int(day.group(2)), int(day.group(1))
        ).isoformat()
    except ValueError:
        return None


def since_start(since: str) -> date:
    """
    Return the first day of a beginning (GR-39).

    input arguments:
    - since: beginning in ISO 8601 of any precision
    dependencies:
    - none
    output arguments:
    First day of the year, month or the day itself (date)
    """
    if _ISO_YEAR.fullmatch(since):
        return date(int(since), 1, 1)
    month = _ISO_MONTH.fullmatch(since)
    if month is not None:
        return date(int(month.group(1)), int(month.group(2)), 1)
    return date.fromisoformat(since)


def since_last_day(since: str) -> date:
    """
    Return the last day of a beginning, e.g. 31.12. of a year.

    input arguments:
    - since: beginning in ISO 8601 of any precision
    dependencies:
    - since_start
    output arguments:
    Last day of the year, month or the day itself (date)
    """
    start = since_start(since)
    if _ISO_YEAR.fullmatch(since):
        return date(start.year, 12, 31)
    if _ISO_MONTH.fullmatch(since):
        following = date(
            start.year + start.month // 12, start.month % 12 + 1, 1
        )
        return following - timedelta(days=1)
    return start


def since_text(since: str | None) -> str:
    """
    Show a beginning in German notation of its precision.

    input arguments:
    - since: beginning in ISO 8601, or None
    dependencies:
    - none
    output arguments:
    Text such as "2005", "03.2020" or "12.06.2024", "" for None
    """
    if since is None:
        return ""
    if _ISO_YEAR.fullmatch(since):
        return since
    month = _ISO_MONTH.fullmatch(since)
    if month is not None:
        return f"{month.group(2)}.{month.group(1)}"
    return date.fromisoformat(since).strftime("%d.%m.%Y")


@dataclass(frozen=True)
class RiskFactorData:
    """
    Checked entry of a risk factor (US-24).

    attributes:
    - kind: smoking or alcohol
    - amount: cigarettes per day or standard glasses per week
    - since: beginning in ISO 8601 of its precision, or None for the
      amount 0 since birth
    """

    kind: RiskKind
    amount: int
    since: str | None


def check_risk_factor(
    kind: RiskKind,
    amount: str,
    since: str,
    today: date,
    birth_date: date,
    taken: Iterable[str | None],
) -> tuple[RiskFactorData | None, dict[str, str]]:
    """
    Check an entry of a risk factor against table 6 and GR-38.

    input arguments:
    - kind: kind of the risk factor
    - amount: amount as entered
    - since: beginning as entered, may be empty for the amount 0
    - today: current day
    - birth_date: date of birth of the person
    - taken: beginnings of the other entries of the same kind
    dependencies:
    - parse_since, since_start, since_last_day
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    number = None
    text = amount.strip()
    if not text:
        errors["amount"] = MSG_REQUIRED
    elif not _AMOUNT.fullmatch(text) or int(text) > kind.limit:
        errors["amount"] = range_message(kind.limit)
    else:
        number = int(text)
    beginning = None
    if since.strip():
        beginning = parse_since(since)
        if beginning is None:
            errors["since"] = MSG_SINCE
        elif since_start(beginning) > today:
            errors["since"] = MSG_FUTURE_DATE
        elif since_last_day(beginning) < birth_date:
            errors["since"] = MSG_BEFORE_BIRTH
    elif number:
        errors["since"] = MSG_SINCE_REQUIRED
    if not errors:
        start = None if beginning is None else since_start(beginning)
        starts = {
            None if other is None else since_start(other) for other in taken
        }
        if start in starts:
            errors["since"] = (
                MSG_NEVER_TAKEN if start is None else MSG_SINCE_TAKEN
            )
    if errors:
        return None, errors
    return RiskFactorData(kind, number, beginning), {}


@dataclass(frozen=True)
class Period:
    """
    Entry of a risk factor with the end of its validity (GR-38).

    attributes:
    - id: primary key of the entry
    - amount: amount of the entry
    - since: beginning in ISO 8601, or None since birth
    - until: beginning of the next entry, or None while it applies
    - version: version for the optimistic lock (GR-08)
    """

    id: int
    amount: int
    since: str | None
    until: str | None
    version: int

    @property
    def text(self) -> str:
        """Return the time of the period, e.g. "2005 bis 03.2020"."""
        return period_text(self)


def _order(since: str | None) -> tuple[int, date]:
    """Sort an entry without beginning first, the others by beginning."""
    return (0, date.min) if since is None else (1, since_start(since))


def course(
    entries: Iterable[tuple[int, int, str | None, int]],
) -> list[Period]:
    """
    Order the entries of one kind into its course (GR-38).

    input arguments:
    - entries: id, amount, beginning and version of each entry
    dependencies:
    - since_start
    output arguments:
    Periods from the earliest to the current one (list)
    """
    ordered = sorted(entries, key=lambda entry: _order(entry[2]))
    return [
        Period(
            id=entry_id,
            amount=amount,
            since=since,
            until=ordered[index + 1][2] if index + 1 < len(ordered) else None,
            version=version,
        )
        for index, (entry_id, amount, since, version) in enumerate(ordered)
    ]


def pack_years(
    periods: list[Period], birth_date: date, today: date
) -> Decimal | None:
    """
    Derive the pack years from the course of smoking (GR-39).

    Each period with cigarettes counts cigarettes per day divided by 20
    times its years, from its first day to the first day of the next
    period or until today; it never starts before birth.

    input arguments:
    - periods: course of smoking
    - birth_date: date of birth of the person
    - today: current day
    dependencies:
    - since_start
    output arguments:
    Pack years rounded to one decimal place, or None if the person has
    no period with cigarettes
    """
    total = Decimal(0)
    smoked = False
    for period in periods:
        if period.amount == 0 or period.since is None:
            continue
        smoked = True
        start = max(since_start(period.since), birth_date)
        end = today if period.until is None else since_start(period.until)
        days = max((end - start).days, 0)
        total += (
            Decimal(period.amount)
            / CIGARETTES_PER_PACK
            * Decimal(days)
            / DAYS_PER_YEAR
        )
    if not smoked:
        return None
    return total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def status_text(kind: RiskKind, periods: list[Period]) -> str:
    """
    Describe the current state of a risk factor (US-24).

    input arguments:
    - kind: kind of the risk factor
    - periods: course of that kind
    dependencies:
    - since_text
    output arguments:
    Text such as "10 Zigaretten pro Tag seit 03.2020",
    "rauchfrei seit 2024", "nie geraucht" or "nicht erfasst"
    """
    if not periods:
        return "nicht erfasst"
    current = periods[-1]
    if current.amount > 0:
        amount = kind.quantity(current.amount)
        return f"{amount} seit {since_text(current.since)}"
    if current.since is None:
        return kind.never_text
    return f"{kind.stopped_text} {since_text(current.since)}"


def period_text(period: Period) -> str:
    """
    Describe the time of a period, e.g. "2005 bis 03.2020" (GR-38).

    input arguments:
    - period: entry with the beginning of the next one
    dependencies:
    - since_text
    output arguments:
    Text of the period (str)
    """
    if period.since is None:
        if period.until is None:
            return "seit Geburt"
        return f"bis {since_text(period.until)}"
    if period.until is None:
        return f"seit {since_text(period.since)}"
    return f"{since_text(period.since)} bis {since_text(period.until)}"

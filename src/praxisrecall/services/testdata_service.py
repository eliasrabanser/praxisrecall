"""
Synthetic test data for the acceptance of the prototype (US-21).

On the first start the application creates fictitious persons with
diagnoses, medication, allergies, vital signs, vaccinations, preventive
examinations, risk factors and family history, the office hours of two
doctors and their
appointments from four weeks back to the end of the following week
(US-21 AK 1, 2). A few persons refused a due measure after being
informed (US-31). Appointments are booked only from Monday to Friday
outside the public holidays in Berlin. All dates are derived from the
day of the first start, so that appointments and due and overdue
measures fit whenever the prototype is accepted (AK 3, 5). Every entry
also receives its entry in the change history, as if the practice team
had documented it. A fixed seed makes the data reproducible.

The same generator creates larger data sets for the measurement of the
response times (NFA-15).
"""

import random
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select

from praxisrecall.config import (
    DEFAULT_TEST_PATIENTS,
    MAX_TEST_PATIENTS,
    MIN_TEST_PATIENTS,
)
from praxisrecall.domain.accounts import display_name_for, username_for
from praxisrecall.domain.appointments import (
    AppointmentKind,
    AppointmentStatus,
    TimeSlot,
    next_free_start,
    week_start,
)
from praxisrecall.domain.clock import local_to_utc, to_local, utc_now
from praxisrecall.domain.family_history import FamilyCondition
from praxisrecall.domain.measures import VACCINATION_PREFIX
from praxisrecall.domain.patients import (
    ContactChannel,
    InsuranceType,
    Sex,
    search_key,
)
from praxisrecall.domain.recall import (
    LEAD_DAYS,
    HintKind,
    HintStatus,
    add_months,
)
from praxisrecall.domain.record import DiagnosisKind
from praxisrecall.domain.refusals import default_follow_up
from praxisrecall.domain.risk_factors import RiskKind, since_start
from praxisrecall.domain.roles import Role
from praxisrecall.persistence.database import Database
from praxisrecall.persistence.models import (
    Allergy,
    Appointment,
    Consent,
    Diagnosis,
    FamilyHistoryEntry,
    MeasureRefusal,
    Medication,
    OfficeHour,
    Patient,
    PreventiveExam,
    RecallHint,
    RiskFactor,
    UserAccount,
    Vaccination,
    VitalSign,
)
from praxisrecall.services.account_service import TEST_PASSWORD
from praxisrecall.services.calendar_service import CalendarService
from praxisrecall.services.history_service import record_change
from praxisrecall.services.passwords import shared_hash
from praxisrecall.services.recall_check import link_hint, run_check
from praxisrecall.services.record_base import snapshot
from praxisrecall.services.testdata_catalog import (
    ACUTE_DIAGNOSES,
    ALLERGIES,
    APPOINTMENT_MIX,
    ASSISTANTS,
    CHRONIC_DIAGNOSES,
    CIGARETTES_AFTER,
    CIGARETTES_BEFORE,
    CIGARETTES_FORMER,
    CIGARETTES_SMOKED,
    DIVERSE_NAMES,
    DOCTORS,
    EASTER_HOLIDAYS,
    EMAIL_DOMAIN,
    EXTERNAL_VACCINATIONS,
    FAMILY_DISEASES,
    FEMALE_NAMES,
    FIXED_HOLIDAYS,
    LAST_NAMES,
    MALE_NAMES,
    PHONE_PREFIX,
    POSTAL_CODES,
    REFUSALS,
    RELATIVE_AGE_OFFSET,
    RESULTS,
    STREETS,
    VACCINES,
)

#: Seed of the random generator. The same seed gives the same persons,
#: records and due measures on any day; only the dates follow the day.
SEED = 21
#: Weeks of past appointments before the current week.
PAST_WEEKS = 4
#: Age groups (from, to) and their share in percent; a general practice
#: treats more older than younger persons.
AGE_GROUPS = (
    (0, 17, 8),
    (18, 34, 18),
    (35, 49, 20),
    (50, 64, 24),
    (65, 92, 30),
)
#: Persons written to the database at once.
_CHUNK = 250


@dataclass(frozen=True)
class TestDataSummary:
    """
    Numbers of the created test data.

    attributes:
    - patients: created persons
    - entries: created entries of the records
    - appointments: created appointments
    - hints: hints per kind or status after the recall check
    """

    __test__ = False

    patients: int
    entries: int
    appointments: int
    hints: dict[str, int] = field(default_factory=dict)


def easter_sunday(year: int) -> date:
    """
    Return Easter Sunday of a year of the Gregorian calendar.

    Anonymous Gregorian algorithm (Meeus/Jones/Butcher).

    input arguments:
    - year: year from 1583
    dependencies:
    - none
    output arguments:
    Easter Sunday (date)
    """
    golden = year % 19
    century, year_of_century = divmod(year, 100)
    leap_centuries, century_rest = divmod(century, 4)
    correction = (century + 8) // 25
    moon = (century - correction + 1) // 3
    epact = (19 * golden + century - leap_centuries - moon + 15) % 30
    leap_years, year_rest = divmod(year_of_century, 4)
    weekday = (32 + 2 * century_rest + 2 * leap_years - epact - year_rest) % 7
    shift = (golden + 11 * epact + 22 * weekday) // 451
    month, day = divmod(epact + weekday - 7 * shift + 114, 31)
    return date(year, month, day + 1)


def public_holidays(year: int) -> set[date]:
    """
    Return the public holidays in Berlin of a year.

    input arguments:
    - year: year from 1583
    dependencies:
    - easter_sunday
    output arguments:
    Days of the public holidays (set of date)
    """
    easter = easter_sunday(year)
    fixed = {date(year, month, day) for month, day in FIXED_HOLIDAYS}
    return fixed | {easter + timedelta(days) for days in EASTER_HOLIDAYS}


def _ascii(text: str) -> str:
    """
    Write a name with plain letters for an e-mail address.

    input arguments:
    - text: name, possibly with umlauts or accents
    dependencies:
    - none
    output arguments:
    Lower-case text of the letters a to z
    """
    for umlaut, plain in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.lower().replace(umlaut, plain)
    decomposed = unicodedata.normalize("NFKD", text.replace("ı", "i"))
    return "".join(char for char in decomposed if "a" <= char <= "z")


@dataclass
class _Person:
    """
    One person while the record is created.

    attributes:
    - patient: stored master data
    - age: age on the day of the first start
    - joined: day the person became a patient of the practice
    - chronic: day of diagnosis per code of the chronic diagnoses
    """

    patient: Patient
    age: int
    joined: date
    chronic: dict[str, date] = field(default_factory=dict)


class _Builder:
    """Create the test data inside one writing unit of work."""

    def __init__(self, session, rng, today, now, staff) -> None:
        """
        Prepare the builder.

        input arguments:
        - session: session of the running writing unit of work
        - rng: random generator with fixed seed
        - today: local day of the first start
        - now: point in time of the first start (UTC)
        - staff: primary keys of the doctors and of the MFA (dict)
        dependencies:
        - none
        output arguments:
        none
        """
        self.session = session
        self.rng = rng
        self.today = today
        self.now = now
        self.doctors = staff["doctors"]
        self.assistants = staff["assistants"]
        self.pending: list[tuple] = []
        self.entries = 0
        self.numbers: set[str] = set()
        self.slots: dict[int, dict[int, list[TimeSlot]]] = {}
        self.busy: dict[tuple, list] = defaultdict(list)
        self.holidays = {
            day
            for year in range(today.year - 1, today.year + 2)
            for day in public_holidays(year)
        }

    # Helpers for days and points in time.

    def day_between(self, first: date, last: date) -> date:
        """Return a random day from first to last (both included)."""
        if last <= first:
            return first
        return first + timedelta(days=self.rng.randint(0, (last - first).days))

    def moment(self, day: date) -> datetime:
        """Return a time (UTC) during practice hours, not after now."""
        local = datetime.combine(
            day, time(self.rng.randint(8, 16), self.rng.randrange(0, 60, 5))
        )
        return min(local_to_utc(local), self.now - timedelta(minutes=1))

    def open_day(self, day: date) -> date:
        """
        Return the day or the last day before it the practice is open.

        The practice is open from Monday to Friday except on public
        holidays. Moving the day draws no random number, so the other
        test data do not depend on the holidays.

        input arguments:
        - day: day to check
        dependencies:
        - none
        output arguments:
        Open day on or before the given day (date)
        """
        while day.weekday() >= 5 or day in self.holidays:
            day -= timedelta(1)
        return day

    def doctor(self) -> int:
        """Return one of the doctors at random."""
        return self.rng.choice(self.doctors)

    def assistant_on(self, day: date) -> int:
        """
        Return the medical assistant at the front desk on a day.

        The assistants take turns day by day. The rotation draws no
        random number, so the other test data do not depend on it.

        input arguments:
        - day: day of the documentation
        dependencies:
        - none
        output arguments:
        Primary key of the medical assistant (int)
        """
        return self.assistants[day.toordinal() % len(self.assistants)]

    # Change history.

    def add(
        self, entity, entry, user_id, day, status_change=None, moment=None
    ) -> None:
        """
        Add an entry and note its entry in the change history.

        input arguments:
        - entity: kind of entry in the change history
        - entry: new entry
        - user_id: person who documented the entry
        - day: day of the documentation
        - status_change: for appointments that are no longer planned,
          the person and point in time of the change of status
        - moment: point in time of the documentation (UTC), or None to
          draw one on the day
        dependencies:
        - moment
        output arguments:
        none
        """
        self.session.add(entry)
        moment = (
            moment or getattr(entry, "created_at", None) or self.moment(day)
        )
        self.pending.append((entity, entry, user_id, moment, status_change))

    def flush(self) -> None:
        """Write the noted entries and their change history (GR-07)."""
        self.session.flush()
        for entity, entry, user_id, moment, status_change in self.pending:
            content = (
                CalendarService.office_hour_content(entry)
                if isinstance(entry, OfficeHour)
                else snapshot(entry)
            )
            if status_change is None:
                record_change(
                    self.session,
                    user_id,
                    entity,
                    entry.id,
                    None,
                    content,
                    moment,
                )
                continue
            planned = dict(content, status=AppointmentStatus.PLANNED.value)
            record_change(
                self.session, user_id, entity, entry.id, None, planned, moment
            )
            changed_by, changed_at = status_change
            record_change(
                self.session,
                changed_by,
                entity,
                entry.id,
                planned,
                content,
                changed_at,
            )
        self.pending.clear()

    # Persons.

    def birth_date(self, age: int) -> date:
        """Return a date of birth giving the age on the first start."""
        latest = add_months(self.today, -12 * age)
        earliest = add_months(self.today, -12 * (age + 1)) + timedelta(days=1)
        return self.day_between(earliest, latest)

    def insurance(self) -> tuple[InsuranceType, str]:
        """Return a unique fictitious insurance number."""
        while True:
            if self.rng.random() < 0.12:
                kind = InsuranceType.PRIVATE
                number = f"PKV-{self.rng.randint(10**7, 10**8 - 1)}"
            else:
                kind = InsuranceType.STATUTORY
                letter = chr(ord("A") + self.rng.randint(0, 25))
                number = f"{letter}{self.rng.randint(10**8, 10**9 - 1)}"
            if number not in self.numbers:
                self.numbers.add(number)
                return kind, number

    def phone(self) -> str:
        """Return a telephone number of the range for media productions."""
        return f"{PHONE_PREFIX}{self.rng.randint(0, 999):03d}"

    def person(self) -> _Person:
        """Create one fictitious person with master data (US-21 AK 1)."""
        rng = self.rng
        low, high, _ = rng.choices(
            AGE_GROUPS, weights=[share for *_, share in AGE_GROUPS]
        )[0]
        age = rng.randint(low, high)
        birth = self.birth_date(age)
        sex = rng.choices((Sex.FEMALE, Sex.MALE, Sex.DIVERSE), (52, 47, 1))[0]
        names = {
            Sex.FEMALE: FEMALE_NAMES,
            Sex.MALE: MALE_NAMES,
            Sex.DIVERSE: DIVERSE_NAMES,
        }[sex]
        first, last = rng.choice(names), rng.choice(LAST_NAMES)
        kind, number = self.insurance()
        joined = max(birth, self.today - timedelta(rng.randint(60, 15 * 365)))
        email = None
        if age >= 16 and rng.random() < 0.45:
            email = (
                f"{_ascii(first)}.{_ascii(last)}{rng.randint(1, 99)}"
                f"@{EMAIL_DOMAIN}"
            )
        emergency = None
        if rng.random() < 0.3 or age < 18:
            relation = (
                "Mutter"
                if age < 18
                else rng.choice(
                    ("Ehepartner:in", "Tochter", "Sohn", "Schwester", "Bruder")
                )
            )
            emergency = (
                f"{relation} {rng.choice(FEMALE_NAMES + MALE_NAMES)} "
                f"{last}, {self.phone()}"
            )
        patient = Patient(
            first_name=first,
            last_name=last,
            birth_date=birth,
            sex=sex,
            insurance_type=kind,
            insurance_number=number,
            address=(
                f"{rng.choice(STREETS)} {rng.randint(1, 120)}, "
                f"{rng.choice(POSTAL_CODES)} Berlin"
                if rng.random() < 0.9
                else None
            ),
            phone=self.phone() if rng.random() < 0.7 else None,
            email=email,
            emergency_contact=emergency,
            search_name=search_key(f"{last} {first}"),
            created_at=self.moment(joined),
        )
        self.add("patient", patient, self.assistant_on(joined), joined)
        return _Person(patient, age, joined)

    # Medical entries.

    def entry(self, entity, entry, user_id, day, moment=None) -> None:
        """Add an entry of the record and count it."""
        self.add(entity, entry, user_id, day, moment=moment)
        self.entries += 1

    def medication(self, person, plan, start, end=None) -> None:
        """Add a medication prescribed in the practice or elsewhere."""
        substance, dosage, schedule, external = plan
        doctor = self.doctor()
        self.entry(
            "medication",
            Medication(
                patient_id=person.patient.id,
                substance=substance,
                dosage=dosage,
                schedule=schedule,
                start_date=start,
                end_date=end,
                prescribed_by_id=None if external else doctor,
                external_source=external,
            ),
            doctor,
            start,
        )

    def diagnoses(self, person: _Person) -> None:
        """Add chronic and acute diagnoses typical for the age."""
        rng, today, age = self.rng, self.today, person.age
        birth = person.patient.birth_date
        for code, designation, min_age, chances, drug in CHRONIC_DIAGNOSES:
            chance = chances[0 if age < 50 else 1 if age < 65 else 2]
            if age < min_age or rng.random() >= chance:
                continue
            earliest = max(add_months(birth, 12 * min_age), person.joined)
            if code == "E11.9" and rng.random() < 0.15:
                earliest = today - timedelta(days=60)
            diagnosed = self.day_between(earliest, today - timedelta(days=14))
            self.entry(
                "diagnosis",
                Diagnosis(
                    patient_id=person.patient.id,
                    icd10_code=code,
                    designation=designation,
                    kind=DiagnosisKind.CHRONIC,
                    diagnosed_on=diagnosed,
                ),
                self.doctor(),
                diagnosed,
            )
            person.chronic[code] = diagnosed
            start = min(diagnosed + timedelta(rng.randint(0, 21)), today)
            self.medication(person, drug, start)
        for code, designation, chance, drug in ACUTE_DIAGNOSES:
            if rng.random() >= chance:
                continue
            diagnosed = self.day_between(
                max(person.joined, today - timedelta(3 * 365)), today
            )
            healed = diagnosed + timedelta(rng.randint(7, 21))
            closed = healed if healed <= today else None
            self.entry(
                "diagnosis",
                Diagnosis(
                    patient_id=person.patient.id,
                    icd10_code=code,
                    designation=designation,
                    kind=DiagnosisKind.ACUTE,
                    diagnosed_on=diagnosed,
                    closed_on=closed,
                ),
                self.doctor(),
                diagnosed,
            )
            if drug is not None:
                end = diagnosed + timedelta(rng.randint(1, 7))
                self.medication(
                    person, drug, diagnosed, end if end <= today else None
                )

    def allergies(self, person: _Person) -> None:
        """Add allergies to about every fifth person."""
        rng = self.rng
        count = 2 if rng.random() < 0.05 else 1 if rng.random() < 0.2 else 0
        for trigger, reaction in rng.sample(ALLERGIES, count):
            recorded = self.day_between(person.joined, self.today)
            self.entry(
                "allergy",
                Allergy(
                    patient_id=person.patient.id,
                    trigger=trigger,
                    reaction=reaction,
                    recorded_on=recorded,
                ),
                self.doctor(),
                recorded,
            )

    def vitals(self, person: _Person) -> None:
        """Add one to four measurements of the last two years."""
        rng, age, sex = self.rng, person.age, person.patient.sex
        if age < 18:
            height = 52 + 7 * age + rng.uniform(-4, 4)
            weight = 3.5 + 3.1 * age + rng.uniform(-2, 2)
        else:
            mean = {Sex.FEMALE: 166, Sex.MALE: 179}.get(sex, 172)
            height = min(205, max(148, rng.gauss(mean, 7)))
            body_mass_index = min(40, max(18, rng.gauss(26, 4)))
            weight = body_mass_index * (height / 100) ** 2
        hypertension = "I10" in person.chronic
        first = max(person.joined, self.today - timedelta(2 * 365))
        days = sorted(
            self.day_between(first, self.today)
            for _ in range(rng.randint(1, 4 if age >= 18 else 2))
        )
        for number, day in enumerate(days):
            systolic = diastolic = None
            if age >= 18:
                systolic = (
                    rng.randint(135, 165)
                    if hypertension
                    else rng.randint(108, 138)
                )
                diastolic = (
                    rng.randint(84, 100)
                    if hypertension
                    else rng.randint(66, 88)
                )
            self.entry(
                "vital_sign",
                VitalSign(
                    patient_id=person.patient.id,
                    measured_at=self.moment(day),
                    height_cm=round(height, 0) if number == 0 else None,
                    weight_kg=round(weight + rng.uniform(-1.5, 1.5), 1),
                    systolic=systolic,
                    diastolic=diastolic,
                ),
                self.assistant_on(day),
                day,
            )

    def _month(self, first_year: int, rng: random.Random) -> str:
        """
        Draw a month from January of a year until two months ago.

        input arguments:
        - first_year: earliest year of the month
        - rng: random generator of the risk factors
        dependencies:
        - none
        output arguments:
        The month in ISO 8601, e.g. "2021-03" (str)
        """
        last = self.today.year * 12 + self.today.month - 1 - 2
        first = min(first_year * 12, last)
        number = rng.randint(first, last)
        return f"{number // 12:04d}-{number % 12 + 1:02d}"

    def _smoking(self, birth: date, rng: random.Random) -> list[tuple]:
        """
        Draw the course of smoking of an adult (US-24).

        About a fifth smoke, some of them cut down; about a quarter
        stopped, a good quarter never smoked, for the rest smoking is
        not recorded.

        input arguments:
        - birth: date of birth of the person
        - rng: random generator of the risk factors
        dependencies:
        - _month
        output arguments:
        Kind, amount and beginning of each entry (list of tuple)
        """
        today, kind = self.today, RiskKind.SMOKING
        start = min(birth.year + rng.randint(15, 22), today.year)
        scenario = rng.random()
        if scenario < 0.22:
            if rng.random() < 0.4 and today.year - start >= 6:
                changed = self._month(max(start + 3, today.year - 8), rng)
                return [
                    (kind, rng.choice(CIGARETTES_BEFORE), str(start)),
                    (kind, rng.choice(CIGARETTES_AFTER), changed),
                ]
            return [(kind, rng.choice(CIGARETTES_SMOKED), str(start))]
        if scenario < 0.45 and today.year - start >= 4:
            first = date(start + 3, 1, 1)
            last = today - timedelta(days=30)
            stopped = first + timedelta(
                days=rng.randint(0, max((last - first).days, 0))
            )
            precision = rng.random()
            if precision < 0.15:
                since = str(stopped.year)
            elif precision < 0.75:
                since = f"{stopped.year:04d}-{stopped.month:02d}"
            else:
                since = stopped.isoformat()
            return [
                (kind, rng.choice(CIGARETTES_FORMER), str(start)),
                (kind, 0, since),
            ]
        if scenario < 0.75:
            return [(kind, 0, None)]
        return []

    def _alcohol(self, birth: date, rng: random.Random) -> list[tuple]:
        """
        Draw the course of alcohol of an adult (US-24).

        input arguments:
        - birth: date of birth of the person
        - rng: random generator of the risk factors
        dependencies:
        - _month
        output arguments:
        Kind, amount and beginning of each entry (list of tuple)
        """
        today, kind = self.today, RiskKind.ALCOHOL
        start = min(birth.year + rng.randint(18, 30), today.year)
        scenario = rng.random()
        if scenario < 0.12:
            return [(kind, 0, None)]
        if scenario < 0.47:
            return [(kind, rng.randint(1, 14), str(start))]
        if scenario < 0.55:
            return [(kind, rng.randint(15, 35), str(start))]
        if scenario < 0.58 and today.year - start >= 4:
            stopped = self._month(max(start + 2, today.year - 10), rng)
            return [
                (kind, rng.randint(20, 40), str(start)),
                (kind, 0, stopped),
            ]
        return []

    def _visit(self, first: date, rng: random.Random) -> tuple:
        """
        Draw the anamnesis of a person: day, point in time and author.

        A doctor or the medical assistant at the front desk documents
        it (table 7).

        input arguments:
        - first: earliest day of the anamnesis
        - rng: random generator of the anamnesis
        dependencies:
        - assistant_on
        output arguments:
        Day, point in time (UTC) and primary key of the author (tuple)
        """
        day = first + timedelta(
            days=rng.randint(0, max((self.today - first).days, 0))
        )
        local = datetime.combine(
            day, time(rng.randint(8, 16), rng.randrange(0, 60, 5))
        )
        moment = min(local_to_utc(local), self.now - timedelta(minutes=1))
        doctor = rng.choice(self.doctors)
        author = doctor if rng.random() < 0.5 else self.assistant_on(day)
        return day, moment, author

    def risk_factors(self, person: _Person, rng: random.Random):
        """
        Add smoking and alcohol of adults from one anamnesis (US-24).

        A random generator of its own leaves the other test data as
        they were before the risk factors existed.

        input arguments:
        - person: person of the record
        - rng: random generator of the risk factors
        dependencies:
        - _smoking, _alcohol, _visit, entry
        output arguments:
        Day, point in time and author of the anamnesis, or None if no
        risk factor was recorded (tuple)
        """
        if person.age < 18:
            return None
        birth = person.patient.birth_date
        found = self._smoking(birth, rng) + self._alcohol(birth, rng)
        if not found:
            return None
        starts = [since_start(since) for _, _, since in found if since]
        visit = self._visit(max([person.joined, *starts]), rng)
        day, moment, author = visit
        for kind, amount, since in found:
            self.entry(
                "risk_factor",
                RiskFactor(
                    patient_id=person.patient.id,
                    kind=kind,
                    amount=amount,
                    since=since,
                ),
                author,
                day,
                moment=moment,
            )
        return visit

    def _family_diseases(self, person: _Person, rng: random.Random) -> list:
        """
        Draw one to three diseases of relatives of a person (US-25).

        The age at onset lies below the approximate age of the relative;
        each relative has a disease at most once (GR-40).

        input arguments:
        - person: person of the record
        - rng: random generator of the family history
        dependencies:
        - FAMILY_DISEASES, RELATIVE_AGE_OFFSET
        output arguments:
        Relative, disease, designation and age at onset of each entry
        (list of tuple)
        """
        wanted = 1 if rng.random() < 0.55 else 2 if rng.random() < 0.65 else 3
        weights = [pattern[-1] for pattern in FAMILY_DISEASES]
        found, seen = [], set()
        for _ in range(wanted * 4):
            if len(found) == wanted:
                break
            relatives, condition, earliest, latest, addition, _ = rng.choices(
                FAMILY_DISEASES, weights
            )[0]
            relative = rng.choice(relatives)
            oldest = min(latest, person.age + RELATIVE_AGE_OFFSET[relative])
            if oldest < earliest or (relative, condition, addition) in seen:
                continue
            seen.add((relative, condition, addition))
            onset = (
                rng.randint(earliest, oldest) if rng.random() < 0.8 else None
            )
            if condition is not FamilyCondition.OTHER and rng.random() < 0.5:
                addition = None
            found.append((relative, condition, addition, onset))
        return found

    def family_history(
        self, person: _Person, rng: random.Random, visit
    ) -> None:
        """
        Add the family history of about three in five persons (US-25).

        It is asked for at the anamnesis of the risk factors, if there
        was one. A random generator of its own leaves the other test
        data as they were before the family history existed.

        input arguments:
        - person: person of the record
        - rng: random generator of the family history
        - visit: day, point in time and author of the anamnesis of the
          risk factors, or None
        dependencies:
        - _visit, _family_diseases, entry
        output arguments:
        none
        """
        scenario = rng.random()
        if scenario < 0.4:
            return
        day, moment, author = visit or self._visit(person.joined, rng)
        found = (
            [(None, FamilyCondition.NONE_KNOWN, None, None)]
            if scenario < 0.55
            else self._family_diseases(person, rng)
        )
        for relative, condition, designation, onset in found:
            self.entry(
                "family_history",
                FamilyHistoryEntry(
                    patient_id=person.patient.id,
                    relative=relative,
                    condition=condition,
                    designation=designation,
                    onset_age=onset,
                    recorded_on=day,
                ),
                author,
                day,
                moment=moment,
            )

    def vaccinate(self, person, code, day) -> None:
        """Add a vaccination given in the practice or recorded later."""
        rng = self.rng
        external = day < person.joined or rng.random() < 0.15
        doctor = self.doctor()
        documented = max(day, person.joined)
        self.entry(
            "vaccination",
            Vaccination(
                patient_id=person.patient.id,
                measure_code=code,
                performed_on=day,
                vaccine=rng.choice(VACCINES[code]),
                batch_number=(
                    None
                    if external
                    else f"{chr(65 + rng.randint(0, 25))}"
                    f"{chr(65 + rng.randint(0, 25))}{rng.randint(1000, 9999)}"
                ),
                vaccinated_by_id=None if external else doctor,
                external_source=(
                    rng.choice(EXTERNAL_VACCINATIONS) if external else None
                ),
            ),
            self.assistant_on(documented),
            documented,
        )

    def examine(self, person, code, day) -> None:
        """Add a preventive examination or follow-up."""
        self.entry(
            "exam",
            PreventiveExam(
                patient_id=person.patient.id,
                measure_code=code,
                performed_on=day,
                result=self.rng.choice(RESULTS[code]),
            ),
            self.doctor(),
            max(day, person.joined),
        )

    def scenario(self, *weights: int) -> int:
        """Choose one of several scenarios by their weights."""
        return self.rng.choices(range(len(weights)), weights)[0]

    def vaccinations(self, person: _Person) -> None:
        """
        Add vaccinations for the recall rules RR-03 and RR-04.

        The recall rules find current, due, overdue and missing
        vaccinations among them (US-21 AK 3).

        input arguments:
        - person: person of the record
        dependencies:
        - scenario, vaccinate
        output arguments:
        none
        """
        rng, today, age = self.rng, self.today, person.age
        if age < 18:
            return
        adult = add_months(person.patient.birth_date, 12 * 18)
        match self.scenario(62, 10, 14, 14):
            case 0:  # current
                last = today - timedelta(rng.randint(60, 9 * 365))
            case 1:  # due within the lead time
                last = add_months(today, -120) + timedelta(rng.randint(1, 28))
            case 2:  # overdue
                last = today - timedelta(rng.randint(10 * 365 + 30, 14 * 365))
            case _:  # missing: incomplete data
                last = None
        if last is not None:
            self.vaccinate(person, "IMPF_TETANUS", last)
        if age >= 60:
            season = date(today.year - (today.month < 10), 10, 1)
            this = self.day_between(season, min(season + timedelta(60), today))
            previous = add_months(this, -12)
            match self.scenario(65, 20, 15):
                case 0:
                    self.vaccinate(person, "IMPF_INFLUENZA", this)
                    if rng.random() < 0.6:
                        self.vaccinate(person, "IMPF_INFLUENZA", previous)
                case 1:
                    self.vaccinate(person, "IMPF_INFLUENZA", previous)
                case _ if age > 66:
                    self.vaccinate(person, "IMPF_INFLUENZA", previous)
            if rng.random() < 0.4:
                day = today - timedelta(rng.randint(30, 6 * 365))
                self.vaccinate(person, "IMPF_PNEUMOKOKKEN", day)
        if rng.random() < 0.3:
            day = today - timedelta(rng.randint(365, 3 * 365))
            self.vaccinate(person, "IMPF_COVID19", max(day, adult))

    def examinations(self, person: _Person) -> None:
        """
        Add preventive examinations and diabetes follow-ups.

        The recall rules RR-01, RR-02 and RR-05 find current, due and
        overdue measures among them (US-21 AK 3).

        input arguments:
        - person: person of the record
        dependencies:
        - scenario, examine
        output arguments:
        none
        """
        rng, today, age = self.rng, self.today, person.age
        birth = person.patient.birth_date
        if 18 <= age < 35:
            first = add_months(birth, 12 * 18)
            if rng.random() < 0.75 and first < today - timedelta(30):
                day = self.day_between(first, today - timedelta(30))
                self.examine(person, "VORS_CHECKUP", day)
        elif age >= 35:
            match self.scenario(60, 12, 20, 8):
                case 0:  # current
                    last = today - timedelta(rng.randint(30, 33 * 30))
                case 1:  # due within the lead time
                    last = add_months(today, -36) + timedelta(
                        rng.randint(1, 28)
                    )
                case 3 if age <= 40:  # never examined
                    last = None
                case _:  # overdue
                    last = today - timedelta(rng.randint(37 * 30, 60 * 30))
            if last is not None:
                self.examine(person, "VORS_CHECKUP", last)
                if rng.random() < 0.6 and age >= 40:
                    self.examine(person, "VORS_CHECKUP", add_months(last, -36))
            if rng.random() < 0.3:
                day = today - timedelta(rng.randint(30, 2 * 365))
                self.examine(person, "VORS_HAUTKREBS", day)
        diagnosed = person.chronic.get("E11.9")
        if diagnosed is None or diagnosed > today - timedelta(85):
            return
        match self.scenario(50, 20, 30):
            case 0:
                last = today - timedelta(rng.randint(14, 60))
            case 1:
                last = today - timedelta(rng.randint(62, 89))
            case _:
                last = today - timedelta(rng.randint(100, 240))
        last = max(last, diagnosed)
        for number in range(rng.randint(1, 4)):
            day = last - timedelta(91 * number)
            if day < diagnosed:
                break
            self.examine(person, "KONTR_DIABETES", day)

    def consents(self, person: _Person) -> None:
        """Add consents to be contacted by e-mail or SMS (US-02)."""
        patient = person.patient
        for channel, available, chance in (
            (ContactChannel.EMAIL, patient.email, 0.7),
            (ContactChannel.SMS, patient.phone, 0.3),
        ):
            if available and self.rng.random() < chance:
                self.entry(
                    "consent",
                    Consent(
                        patient_id=patient.id,
                        channel=channel,
                        granted_on=person.joined,
                    ),
                    self.assistant_on(person.joined),
                    person.joined,
                )

    # Office hours and appointments.

    def office_hours(self, keys: dict[str, int]) -> None:
        """Create the office hours of the doctors (US-12 AK 5)."""
        setup = self.open_day(self.today - timedelta(90))
        for _, first_name, last_name, week in DOCTORS:
            doctor_id = keys[username_for(first_name, last_name)]
            self.slots[doctor_id] = defaultdict(list)
            for weekday, windows in week.items():
                for hour, minute, end_hour, end_minute in windows:
                    slot = TimeSlot(
                        time(hour, minute), time(end_hour, end_minute)
                    )
                    self.slots[doctor_id][weekday].append(slot)
                    self.add(
                        "office_hour",
                        OfficeHour(
                            doctor_id=doctor_id,
                            weekday=weekday,
                            starts=slot.start,
                            ends=slot.end,
                        ),
                        self.assistant_on(setup),
                        setup,
                    )

    def candidates(self, persons, kind) -> list[_Person]:
        """Return the persons who suit a kind of appointment."""
        if kind is AppointmentKind.ACUTE:
            return persons
        if kind is AppointmentKind.FOLLOW_UP:
            chronic = [person for person in persons if person.chronic]
            return chronic or persons
        minimum = 35 if kind is AppointmentKind.PREVENTION else 18
        return [person for person in persons if person.age >= minimum]

    def appointment(
        self, patient_id, doctor_id, start, minutes, kind, planned=False
    ) -> Appointment:
        """
        Create one appointment with a status that fits its time.

        Past appointments are completed, a few of all are cancelled;
        cancelled appointments free their period (GR-17).

        input arguments:
        - patient_id: person of the appointment
        - doctor_id: doctor of the appointment
        - start: local beginning
        - minutes: duration in minutes
        - kind: kind of appointment
        - planned: True to keep the appointment planned in any case
        dependencies:
        - add
        output arguments:
        The new appointment (Appointment)
        """
        rng, now = self.rng, self.now
        starts_at = local_to_utc(start)
        ends_at = starts_at + timedelta(minutes=minutes)
        booking_day = self.open_day(
            min(start.date() - timedelta(rng.randint(1, 21)), self.today)
        )
        booked = self.moment(booking_day)
        status, change = AppointmentStatus.PLANNED, None
        if planned:
            pass
        elif rng.random() < 0.07:
            status = AppointmentStatus.CANCELLED
            last_day = min(start.date() - timedelta(1), self.today)
            day = self.open_day(self.day_between(booking_day, last_day))
            moment = self.moment(day)
            cancelled = min(max(moment, booked + timedelta(minutes=5)), now)
            change = (self.assistant_on(day), cancelled)
        elif ends_at <= now:
            status = AppointmentStatus.COMPLETED
            change = (doctor_id, ends_at)
        entry = Appointment(
            patient_id=patient_id,
            doctor_id=doctor_id,
            starts_at=starts_at,
            duration_minutes=minutes,
            kind=kind,
            status=status,
            created_at=booked,
        )
        booked_by = self.assistant_on(booking_day)
        self.add("appointment", entry, booked_by, None, change)
        if status is not AppointmentStatus.CANCELLED:
            self.busy[(doctor_id, start.date())].append(
                (start, start + timedelta(minutes=minutes))
            )
        return entry

    def appointments(self, persons: list[_Person]) -> int:
        """
        Fill the office hours with appointments (US-21 AK 2).

        About two thirds of the office hours are booked, from four weeks
        back to the end of the following week, without overlaps (GR-16)
        and without public holidays.

        input arguments:
        - persons: persons of the test data
        dependencies:
        - candidates, appointment
        output arguments:
        Number of created appointments (int)
        """
        rng = self.rng
        kinds = [kind for kind, _ in APPOINTMENT_MIX]
        shares = [share for _, share in APPOINTMENT_MIX]
        first = week_start(self.today) - timedelta(weeks=PAST_WEEKS)
        count = 0
        for offset in range((PAST_WEEKS + 2) * 7):
            day = first + timedelta(offset)
            if day in self.holidays:
                continue
            seen: set[int] = set()
            for doctor_id, week in self.slots.items():
                for slot in week.get(day.weekday(), []):
                    cursor, end = slot.on(day)
                    while cursor < end:
                        if rng.random() < 0.3:
                            gap = rng.choice((5, 10, 15, 20))
                            cursor += timedelta(minutes=gap)
                            continue
                        kind = rng.choices(kinds, shares)[0]
                        minutes = kind.default_minutes
                        if kind is AppointmentKind.ACUTE:
                            minutes = rng.choice((10, 10, 15))
                        if cursor + timedelta(minutes=minutes) > end:
                            break
                        pool = [
                            person
                            for person in self.candidates(persons, kind)
                            if person.patient.id not in seen
                        ]
                        if not pool:
                            break
                        person = rng.choice(pool)
                        seen.add(person.patient.id)
                        self.appointment(
                            person.patient.id, doctor_id, cursor, minutes, kind
                        )
                        cursor += timedelta(minutes=minutes)
                        count += 1
        return count

    def plan_hints(self, limit: int, planner: random.Random) -> int:
        """
        Book appointments in the following week for some open hints.

        The practice team would do the same from D09 (US-15); the hints
        are planned afterwards (GR-23). A random generator of its own
        chooses the same hints on any day, however many holidays have
        shortened the appointments before.

        input arguments:
        - limit: highest number of hints to plan
        - planner: random generator with fixed seed for the planning
        dependencies:
        - next_free_start, appointment, link_hint
        output arguments:
        Number of planned hints (int)
        """
        hints = list(
            self.session.scalars(
                select(RecallHint)
                .where(
                    RecallHint.status == HintStatus.OPEN,
                    RecallHint.kind.in_((HintKind.DUE, HintKind.OVERDUE)),
                )
                .order_by(RecallHint.id)
            )
        )
        planner.shuffle(hints)
        monday = week_start(self.today) + timedelta(weeks=1)
        days = [
            day
            for day in (monday + timedelta(offset) for offset in range(5))
            if day not in self.holidays
        ]
        planned = 0
        for hint in hints[:limit] if days else []:
            kind = hint.rule.appointment_kind
            for _ in range(10):
                day = planner.choice(days)
                doctor_id = planner.choice(self.doctors)
                slots = self.slots[doctor_id].get(day.weekday(), [])
                start = next_free_start(
                    day,
                    kind.default_minutes,
                    slots,
                    self.busy[(doctor_id, day)],
                    datetime.combine(day, time.min),
                )
                if start is None:
                    continue
                entry = self.appointment(
                    hint.patient_id,
                    doctor_id,
                    start,
                    kind.default_minutes,
                    kind,
                    planned=True,
                )
                self.flush()
                if link_hint(self.session, hint.id, entry):
                    planned += 1
                break
        return planned

    def decline_hints(self, limit: int, decider: random.Random) -> int:
        """
        Document refusals of some open due and overdue hints (US-31).

        The refused measures differ as far as possible. A doctor
        informed each person during the last weeks, at the
        earliest when the measure was shown as due; the follow-up is
        preset (GR-36) and lies in the future. One further refusal lies
        thirteen months back, so that its follow-up has come and the
        hint is open again (GR-35). A random generator of its own
        chooses the same hints on any day.

        input arguments:
        - limit: number of refusals whose follow-up lies ahead
        - decider: random generator with fixed seed for the refusals
        dependencies:
        - default_follow_up, open_day, entry
        output arguments:
        Number of documented refusals (int)
        """
        hints = list(
            self.session.scalars(
                select(RecallHint)
                .where(
                    RecallHint.status == HintStatus.OPEN,
                    RecallHint.kind.in_((HintKind.DUE, HintKind.OVERDUE)),
                )
                .order_by(RecallHint.id)
            )
        )
        decider.shuffle(hints)
        chosen, codes = [], set()
        for hint in hints:
            if hint.rule.measure_code not in codes:
                chosen.append(hint)
                codes.add(hint.rule.measure_code)
        chosen = [
            *chosen[:limit],
            *(hint for hint in hints if hint not in chosen),
        ][:limit]
        long_ago = add_months(self.today, -13)
        earlier = [
            hint
            for hint in hints
            if hint not in chosen and hint.due_on <= long_ago
        ][:1]
        documented = 0
        for hint in [*chosen, *earlier]:
            rule = hint.rule
            if hint in earlier:
                refused_on = self.open_day(long_ago)
            else:
                first = max(
                    self.today - timedelta(days=60),
                    hint.due_on - timedelta(days=LEAD_DAYS),
                )
                refused_on = self.open_day(
                    first
                    + timedelta(
                        days=decider.randint(0, (self.today - first).days)
                    )
                )
            doctor = decider.choice(self.doctors)
            vaccination = rule.measure_code.startswith(VACCINATION_PREFIX)
            self.entry(
                "refusal",
                MeasureRefusal(
                    patient_id=hint.patient_id,
                    measure_code=rule.measure_code,
                    refused_on=refused_on,
                    follow_up_on=default_follow_up(
                        refused_on, rule.interval_months
                    ),
                    explanation=decider.choice(REFUSALS[vaccination]),
                    informed_by_id=doctor,
                ),
                doctor,
                refused_on,
            )
            documented += 1
        self.flush()
        return documented


class TestDataService:
    """Create the synthetic test data (US-21, NFA-15)."""

    __test__ = False

    def __init__(
        self, database: Database, clock: Callable[[], datetime] = utc_now
    ) -> None:
        """
        Create the service.

        input arguments:
        - database: practice database
        - clock: function that returns the current time in UTC
        dependencies:
        - none
        output arguments:
        none
        """
        self._database = database
        self._clock = clock

    @staticmethod
    def _staff(session, now) -> dict:
        """
        Determine the staff, adding the second doctor and two MFA.

        input arguments:
        - session: session of the running writing unit of work
        - now: current point in time (UTC)
        dependencies:
        - shared_hash
        output arguments:
        Primary keys of the doctors by user name and of the active MFA
        (dict)
        """
        accounts = {
            account.username: account
            for account in session.scalars(select(UserAccount))
        }
        staff = [(*names, Role.DOCTOR) for *names, _ in DOCTORS]
        staff += [(*names, Role.MEDICAL_ASSISTANT) for names in ASSISTANTS]
        for title, first_name, last_name, role in staff:
            username = username_for(first_name, last_name)
            if username not in accounts:
                account = UserAccount(
                    username=username,
                    title=title,
                    first_name=first_name,
                    last_name=last_name,
                    display_name=display_name_for(
                        title, first_name, last_name
                    ),
                    role=role,
                    active=True,
                    password_hash=shared_hash(TEST_PASSWORD),
                    must_change_password=False,
                    is_test_account=True,
                    failed_attempts=0,
                    locked_until=None,
                    created_at=now,
                )
                session.add(account)
                accounts[username] = account
        session.flush()
        keys = {
            username_for(first, last): accounts[username_for(first, last)].id
            for _, first, last, _ in DOCTORS
        }
        assistants = sorted(
            account.id
            for account in accounts.values()
            if account.role is Role.MEDICAL_ASSISTANT and account.active
        )
        return {
            "keys": keys,
            "doctors": list(keys.values()),
            "assistants": assistants or list(keys.values())[:1],
        }

    def generate(
        self, patients: int = DEFAULT_TEST_PATIENTS, seed: int = SEED
    ) -> TestDataSummary:
        """
        Create the test data relative to the current day (US-21).

        input arguments:
        - patients: number of persons, 50 to 10,000
        - seed: seed of the random generator
        dependencies:
        - _Builder, run_check
        output arguments:
        Numbers of the created data (TestDataSummary)
        """
        patients = min(max(patients, MIN_TEST_PATIENTS), MAX_TEST_PATIENTS)
        now = self._clock()
        today = to_local(now).date()
        # Reproducible synthetic data, not a security purpose.
        rng = random.Random(seed)  # noqa: S311
        planner = random.Random(seed + 1)  # noqa: S311
        decider = random.Random(seed + 2)  # noqa: S311
        risky = random.Random(seed + 3)  # noqa: S311
        familial = random.Random(seed + 4)  # noqa: S311
        with self._database.unit_of_work(write=True) as uow:
            session = uow.session
            staff = self._staff(session, now)
            builder = _Builder(session, rng, today, now, staff)
            builder.office_hours(staff["keys"])
            persons = []
            for start in range(0, patients, _CHUNK):
                chunk = [
                    builder.person()
                    for _ in range(min(_CHUNK, patients - start))
                ]
                builder.flush()
                for person in chunk:
                    builder.diagnoses(person)
                    builder.allergies(person)
                    builder.vitals(person)
                    builder.vaccinations(person)
                    builder.examinations(person)
                    builder.consents(person)
                    visit = builder.risk_factors(person, risky)
                    builder.family_history(person, familial, visit)
                builder.flush()
                persons.extend(chunk)
            appointments = builder.appointments(persons)
            builder.flush()
            run_check(session, today, now)
            appointments += builder.plan_hints(max(3, patients // 15), planner)
            builder.decline_hints(max(2, patients // 30), decider)
            run_check(session, today, now)
            counts = Counter(
                hint.status.label
                if hint.status in (HintStatus.PLANNED, HintStatus.DECLINED)
                else hint.kind.label
                for hint in session.scalars(
                    select(RecallHint).where(
                        RecallHint.status != HintStatus.CLOSED
                    )
                )
            )
            return TestDataSummary(
                patients=session.scalar(select(func.count(Patient.id))),
                entries=builder.entries,
                appointments=appointments,
                hints=dict(counts),
            )

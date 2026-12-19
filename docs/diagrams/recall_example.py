"""
Simplified example of the recall check in PraxisRecall.

The module illustrates the business rules GR-19 to GR-22 without a
database, user interface, status handling or logging.  Identifiers and
comments are written in English; texts shown to users are German.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

# German labels of the hint kinds as they appear in the user interface.
HINT_LABELS = {
    "due": "fällig",
    "overdue": "überfällig",
    "incomplete": "Daten unvollständig",
}


def add_months(start: date, months: int) -> date:
    """
    Add a number of months to a date.

    If the day does not exist in the target month (e.g. the 31st),
    the last day of that month is used instead.

    input arguments:
    - start: date to start from
    - months: number of months to add (int)
    dependencies:
    - none
    output arguments:
    The shifted date
    """
    # Split the month offset into whole years and the target month.
    year_offset, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + year_offset, month_index + 1
    # Fall back to earlier days until the date exists in that month.
    for day in (start.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue


@dataclass
class Patient:
    """
    Patient with the data required for the recall check.

    attributes:
    - date_of_birth: date of birth
    - sex: sex as internal code, e.g. "female" or "male"
    - diagnoses: ICD-10 codes of the open diagnoses
    - measures: dates of performed measures per measure code
    """

    date_of_birth: date
    sex: str
    diagnoses: list = field(default_factory=list)
    measures: dict = field(default_factory=dict)

    def age(self, reference_date: date) -> int:
        """
        Calculate the age of the patient in completed years.

        input arguments:
        - reference_date: date on which the age is determined
        dependencies:
        - none
        output arguments:
        The age in completed years (int)
        """
        birth = self.date_of_birth
        # Subtract one year if the birthday has not yet been reached.
        before_birthday = ((reference_date.month, reference_date.day)
                           < (birth.month, birth.day))
        return reference_date.year - birth.year - before_birthday


@dataclass
class Hint:
    """
    Recall hint that results from checking one rule for one patient.

    attributes:
    - kind: "due", "overdue" or "incomplete" (see HINT_LABELS)
    - due_date: due date, or None if the data are incomplete
    - reason: German explanation shown to the practice team
    """

    kind: str
    due_date: Optional[date]
    reason: str


@dataclass
class RecallRule:
    """
    Recall rule that defines when a preventive measure is due.

    attributes:
    - name: German name of the measure shown in the user interface
    - measure_code: code of the measure, e.g. "IMPF_TETANUS"
    - min_age: minimum age in years
    - max_age: maximum age in years, or None without upper limit
    - sex: required sex as internal code, or None for all patients
    - icd10_prefix: required diagnosis prefix, or None
    - interval_months: interval between two measures in months
    - one_time: True if the measure is performed only once
    - due_without_prior_event: True if the measure is due from the
      minimum age on even without a documented prior measure
    """

    name: str
    measure_code: str
    min_age: int
    max_age: Optional[int] = None
    sex: Optional[str] = None
    icd10_prefix: Optional[str] = None
    interval_months: Optional[int] = None
    one_time: bool = False
    due_without_prior_event: bool = False

    def is_applicable(self, patient: Patient, reference_date: date) -> bool:
        """
        Check whether the rule applies to a patient (GR-19).

        input arguments:
        - patient: patient to be checked (Patient)
        - reference_date: date of the check
        dependencies:
        - Patient.age
        output arguments:
        True if age, sex and diagnosis match the rule, otherwise False
        """
        age = patient.age(reference_date)
        if age < self.min_age:
            return False
        if self.max_age is not None and age > self.max_age:
            return False
        if self.sex and patient.sex != self.sex:
            return False
        if self.icd10_prefix and not any(
                code.startswith(self.icd10_prefix)
                for code in patient.diagnoses):
            return False
        return True

    def check(self, patient: Patient, reference_date: date,
              lead_days: int = 30) -> Optional[Hint]:
        """
        Determine the recall hint of the rule for a patient (GR-20 to GR-22).

        input arguments:
        - patient: patient to be checked (Patient)
        - reference_date: date of the check
        - lead_days: number of days in advance a measure counts as due
        dependencies:
        - add_months, RecallRule.is_applicable
        output arguments:
        A Hint, or None if the rule does not apply, a one-time measure
        has been completed or the due date lies beyond the lead time
        """
        if not self.is_applicable(patient, reference_date):
            return None
        last = max(patient.measures.get(self.measure_code, []), default=None)
        # A measure is due at the earliest when the minimum age is reached.
        from_age = add_months(patient.date_of_birth, 12 * self.min_age)
        if last is not None:
            if self.one_time:
                return None  # The one-time measure has been completed.
            due = max(add_months(last, self.interval_months), from_age)
            reason = (f"Letzte Maßnahme am {last:%d.%m.%Y}; "
                      f"Intervall {self.interval_months} Monate")
        elif self.due_without_prior_event:
            due = from_age
            reason = f"Keine Vormaßnahme; fällig ab Alter {self.min_age}"
        else:
            return Hint("incomplete", None,
                        f"Keine Maßnahme {self.measure_code} dokumentiert")
        if due > reference_date + timedelta(days=lead_days):
            return None  # The due date lies beyond the lead time.
        kind = "overdue" if due < reference_date else "due"
        return Hint(kind, due, f"{self.name}: {reason}")


if __name__ == "__main__":
    # Check the tetanus rule for two synthetic patients.
    tetanus = RecallRule("Tetanus-Auffrischimpfung", "IMPF_TETANUS",
                         min_age=18, interval_months=120)
    anna = Patient(date(1968, 4, 12), "female", ["E11.9"],
                   {"IMPF_TETANUS": [date(2015, 3, 12)]})
    jonas = Patient(date(1992, 1, 5), "male")
    for person in (anna, jonas):
        hint = tetanus.check(person, date(2026, 11, 6))
        # Print the hint as it would be labelled in the user interface.
        if hint is not None:
            print(f"{HINT_LABELS[hint.kind]}: {hint.reason}")

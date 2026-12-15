"""
Rules for the family history of the medical record (US-25, Ä-38).

An entry names a relative of the first or second degree and a disease
from fixed lists, so that entries stay uniform (AE-40). The diseases
follow the family history of the health check-up (Gesundheits-
untersuchungs-Richtlinie, annex 1) and add stroke, ovarian and
prostate cancer. "Andere Erkrankung" needs a name of its own; every
other disease takes an optional addition such as "Typ 2". The age at
onset is optional (GR-40). The entry without relative documents that
no diseases in the family are known; entries are lifted with a date
instead of deleted (GR-41).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from praxisrecall.domain.patients import MSG_REQUIRED
from praxisrecall.domain.record import text_length_message
from praxisrecall.domain.risk_factors import range_message


class Relative(StrEnum):
    """Relative in the family history (enumeration Verwandtschaft)."""

    MOTHER = "mother"
    FATHER = "father"
    SISTER = "sister"
    BROTHER = "brother"
    DAUGHTER = "daughter"
    SON = "son"
    MATERNAL_GRANDMOTHER = "maternal_grandmother"
    MATERNAL_GRANDFATHER = "maternal_grandfather"
    PATERNAL_GRANDMOTHER = "paternal_grandmother"
    PATERNAL_GRANDFATHER = "paternal_grandfather"
    MATERNAL_AUNT = "maternal_aunt"
    MATERNAL_UNCLE = "maternal_uncle"
    PATERNAL_AUNT = "paternal_aunt"
    PATERNAL_UNCLE = "paternal_uncle"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return _RELATIVE_LABELS[self]

    @property
    def degree(self) -> int:
        """Return the degree of kinship: 1 for parents, siblings, children."""
        return 1 if self in _FIRST_DEGREE else 2

    @property
    def single(self) -> bool:
        """Return True if the value names exactly one person (GR-40)."""
        return self not in _SEVERAL


_RELATIVE_LABELS = {
    Relative.MOTHER: "Mutter",
    Relative.FATHER: "Vater",
    Relative.SISTER: "Schwester",
    Relative.BROTHER: "Bruder",
    Relative.DAUGHTER: "Tochter",
    Relative.SON: "Sohn",
    Relative.MATERNAL_GRANDMOTHER: "Großmutter mütterlicherseits",
    Relative.MATERNAL_GRANDFATHER: "Großvater mütterlicherseits",
    Relative.PATERNAL_GRANDMOTHER: "Großmutter väterlicherseits",
    Relative.PATERNAL_GRANDFATHER: "Großvater väterlicherseits",
    Relative.MATERNAL_AUNT: "Tante mütterlicherseits",
    Relative.MATERNAL_UNCLE: "Onkel mütterlicherseits",
    Relative.PATERNAL_AUNT: "Tante väterlicherseits",
    Relative.PATERNAL_UNCLE: "Onkel väterlicherseits",
}
_FIRST_DEGREE = frozenset(
    {
        Relative.MOTHER,
        Relative.FATHER,
        Relative.SISTER,
        Relative.BROTHER,
        Relative.DAUGHTER,
        Relative.SON,
    }
)
#: Values that may stand for several persons, e.g. two sisters.
_SEVERAL = frozenset(
    {
        Relative.SISTER,
        Relative.BROTHER,
        Relative.DAUGHTER,
        Relative.SON,
        Relative.MATERNAL_AUNT,
        Relative.MATERNAL_UNCLE,
        Relative.PATERNAL_AUNT,
        Relative.PATERNAL_UNCLE,
    }
)


class FamilyCondition(StrEnum):
    """Disease in the family history (enumeration Erkrankung, AE-40)."""

    HYPERTENSION = "hypertension"
    CORONARY_DISEASE = "coronary_disease"
    STROKE = "stroke"
    ARTERIAL_DISEASE = "arterial_disease"
    DIABETES = "diabetes"
    LIPID_DISORDER = "lipid_disorder"
    KIDNEY_DISEASE = "kidney_disease"
    LUNG_DISEASE = "lung_disease"
    BREAST_CANCER = "breast_cancer"
    OVARIAN_CANCER = "ovarian_cancer"
    COLORECTAL_CANCER = "colorectal_cancer"
    PROSTATE_CANCER = "prostate_cancer"
    MELANOMA = "melanoma"
    OTHER_CANCER = "other_cancer"
    OTHER = "other"
    NONE_KNOWN = "none_known"

    @property
    def label(self) -> str:
        """Return the German name of the value."""
        return _CONDITION_LABELS[self]


_CONDITION_LABELS = {
    FamilyCondition.HYPERTENSION: "Bluthochdruck",
    FamilyCondition.CORONARY_DISEASE: (
        "Koronare Herzkrankheit oder Herzinfarkt"
    ),
    FamilyCondition.STROKE: "Schlaganfall",
    FamilyCondition.ARTERIAL_DISEASE: "Andere arterielle Verschlusskrankheit",
    FamilyCondition.DIABETES: "Diabetes mellitus",
    FamilyCondition.LIPID_DISORDER: "Fettstoffwechselstörung",
    FamilyCondition.KIDNEY_DISEASE: "Nierenkrankheit",
    FamilyCondition.LUNG_DISEASE: "Lungenkrankheit",
    FamilyCondition.BREAST_CANCER: "Brustkrebs",
    FamilyCondition.OVARIAN_CANCER: "Eierstockkrebs",
    FamilyCondition.COLORECTAL_CANCER: "Darmkrebs",
    FamilyCondition.PROSTATE_CANCER: "Prostatakrebs",
    FamilyCondition.MELANOMA: "Schwarzer Hautkrebs (Melanom)",
    FamilyCondition.OTHER_CANCER: "Andere Krebserkrankung",
    FamilyCondition.OTHER: "Andere Erkrankung",
    FamilyCondition.NONE_KNOWN: "keine bekannt",
}

#: Choices of the relative, grouped by degree (form D05).
RELATIVE_GROUPS = [
    (
        f"Verwandte {degree}. Grades",
        [
            (value.value, value.label)
            for value in Relative
            if value.degree == degree
        ],
    )
    for degree in (1, 2)
]
#: Choices of the disease, grouped like the health check-up (form D05).
CONDITION_GROUPS = [
    (
        group,
        [(value.value, value.label) for value in values],
    )
    for group, values in (
        (
            "Herz und Gefäße",
            (
                FamilyCondition.HYPERTENSION,
                FamilyCondition.CORONARY_DISEASE,
                FamilyCondition.STROKE,
                FamilyCondition.ARTERIAL_DISEASE,
            ),
        ),
        (
            "Stoffwechsel",
            (FamilyCondition.DIABETES, FamilyCondition.LIPID_DISORDER),
        ),
        (
            "Niere und Lunge",
            (FamilyCondition.KIDNEY_DISEASE, FamilyCondition.LUNG_DISEASE),
        ),
        (
            "Krebserkrankungen",
            (
                FamilyCondition.BREAST_CANCER,
                FamilyCondition.OVARIAN_CANCER,
                FamilyCondition.COLORECTAL_CANCER,
                FamilyCondition.PROSTATE_CANCER,
                FamilyCondition.MELANOMA,
                FamilyCondition.OTHER_CANCER,
            ),
        ),
        ("Sonstige", (FamilyCondition.OTHER,)),
    )
]

#: Longest name of a disease or addition (table 6, Ä-38).
MAX_DESIGNATION_LENGTH = 100
#: Highest age at onset in years (table 6, Ä-38).
MAX_ONSET_AGE = 120

MSG_CHOICE = "Bitte einen Eintrag aus der Liste wählen."
MSG_DESIGNATION_REQUIRED = "Bitte die Erkrankung benennen."
MSG_DUPLICATE = (
    "Diese Erkrankung ist für diese Person bereits erfasst. Bitte die "
    "vorhandene Angabe bearbeiten."
)
MSG_NONE_KNOWN_EXISTS = "„keine bekannt“ ist bereits dokumentiert."
MSG_ENTRY_EXISTS = (
    "„keine bekannt“ ist nur wählbar, wenn keine Erkrankung in der Familie "
    "erfasst ist."
)


def _choice(enum_class, value: str, errors: dict, field: str):
    """
    Read a value chosen from a list.

    input arguments:
    - enum_class: enumeration of the permitted values
    - value: submitted value
    - errors: dictionary that receives messages per field
    - field: name of the field for messages
    dependencies:
    - none
    output arguments:
    The member of the enumeration, or None after noting a message
    """
    if not value.strip():
        errors[field] = MSG_REQUIRED
        return None
    try:
        chosen = enum_class(value.strip())
    except ValueError:
        chosen = None
    if chosen is None or chosen is FamilyCondition.NONE_KNOWN:
        errors[field] = MSG_CHOICE
        return None
    return chosen


def _same_disease(
    condition: FamilyCondition, designation: str | None
) -> tuple[FamilyCondition, str | None]:
    """Return what makes two entries of one person the same (GR-40)."""
    if condition is FamilyCondition.OTHER:
        return condition, (designation or "").casefold()
    return condition, None


@dataclass(frozen=True)
class FamilyHistoryData:
    """
    Checked entry of the family history (US-25).

    attributes:
    - relative: relative who had the disease
    - condition: disease from the list
    - designation: name of another disease or an addition, or None
    - onset_age: age of the relative at onset in years, or None
    """

    relative: Relative
    condition: FamilyCondition
    designation: str | None
    onset_age: int | None


def check_family_history(
    relative: str,
    condition: str,
    designation: str,
    onset_age: str,
    taken: Iterable[tuple[Relative, FamilyCondition, str | None]],
) -> tuple[FamilyHistoryData | None, dict[str, str]]:
    """
    Check an entry of the family history against table 6 and GR-40.

    input arguments:
    - relative: submitted value of the relative
    - condition: submitted value of the disease
    - designation: name or addition as entered
    - onset_age: age at onset as entered, may be empty
    - taken: relative, disease and designation of the other active
      entries of the record
    dependencies:
    - _choice, _same_disease, text_length_message, range_message
    output arguments:
    Checked data and an empty dictionary, or None and the messages
    """
    errors: dict[str, str] = {}
    chosen_relative = _choice(Relative, relative, errors, "relative")
    chosen_condition = _choice(FamilyCondition, condition, errors, "condition")
    name = designation.strip() or None
    if name is None and chosen_condition is FamilyCondition.OTHER:
        errors["designation"] = MSG_DESIGNATION_REQUIRED
    elif name is not None and len(name) > MAX_DESIGNATION_LENGTH:
        errors["designation"] = text_length_message(MAX_DESIGNATION_LENGTH)
    age = None
    text = onset_age.strip()
    if text:
        if not text.isascii() or not text.isdigit() or len(text) > 3:
            errors["onset_age"] = range_message(MAX_ONSET_AGE)
        elif int(text) > MAX_ONSET_AGE:
            errors["onset_age"] = range_message(MAX_ONSET_AGE)
        else:
            age = int(text)
    if not errors and chosen_relative.single:
        same = _same_disease(chosen_condition, name)
        for other_relative, other_condition, other_name in taken:
            if other_relative is chosen_relative and (
                _same_disease(other_condition, other_name) == same
            ):
                errors["condition"] = MSG_DUPLICATE
                break
    if errors:
        return None, errors
    return FamilyHistoryData(chosen_relative, chosen_condition, name, age), {}


def condition_text(condition: FamilyCondition, designation: str | None) -> str:
    """
    Name the disease of an entry, e.g. "Diabetes mellitus (Typ 2)".

    input arguments:
    - condition: disease from the list
    - designation: name of another disease or an addition, or None
    dependencies:
    - none
    output arguments:
    The name of another disease itself, otherwise the name from the list
    with the addition in brackets (str)
    """
    if condition is FamilyCondition.OTHER and designation:
        return designation
    if designation:
        return f"{condition.label} ({designation})"
    return condition.label


def entry_order(
    relative: Relative | None, condition: FamilyCondition, entry_id: int
) -> tuple[int, int, int, int]:
    """
    Sort entries: first degree first, then by relative and disease.

    input arguments:
    - relative: relative of the entry, None for "keine bekannt"
    - condition: disease of the entry
    - entry_id: primary key, so that equal entries keep their order
    dependencies:
    - none
    output arguments:
    Sort key (tuple)
    """
    if relative is None:
        return (0, 0, 0, entry_id)
    return (
        relative.degree,
        list(Relative).index(relative),
        list(FamilyCondition).index(condition),
        entry_id,
    )

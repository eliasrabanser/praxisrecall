"""Tests of the rules of the family history (US-25, GR-40, Ä-38)."""

import pytest

from praxisrecall.domain.family_history import (
    CONDITION_GROUPS,
    MSG_CHOICE,
    MSG_DESIGNATION_REQUIRED,
    MSG_DUPLICATE,
    RELATIVE_GROUPS,
    FamilyCondition,
    Relative,
    check_family_history,
    condition_text,
    entry_order,
)
from praxisrecall.domain.patients import MSG_REQUIRED

AGE_MESSAGE = "Bitte einen Wert zwischen 0 und 120 eingeben."


def check(relative="mother", condition="colorectal_cancer", **fields):
    """Check an entry with sensible defaults and no other entries."""
    return check_family_history(
        relative,
        condition,
        fields.get("designation", ""),
        fields.get("onset_age", ""),
        fields.get("taken", []),
    )


def test_degree_and_single_persons():
    """Parents, siblings, children are first degree; aunts may be many."""
    assert Relative.MOTHER.degree == 1
    assert Relative.SON.degree == 1
    assert Relative.PATERNAL_GRANDFATHER.degree == 2
    assert Relative.MATERNAL_AUNT.degree == 2
    assert Relative.FATHER.single
    assert Relative.MATERNAL_GRANDMOTHER.single
    assert not Relative.SISTER.single
    assert not Relative.PATERNAL_UNCLE.single
    assert len({relative.label for relative in Relative}) == len(Relative)


def test_choices_are_grouped():
    """The forms group relatives by degree and diseases by area."""
    assert [group for group, _ in RELATIVE_GROUPS] == [
        "Verwandte 1. Grades",
        "Verwandte 2. Grades",
    ]
    assert [len(choices) for _, choices in RELATIVE_GROUPS] == [6, 8]
    offered = [
        value for _, choices in CONDITION_GROUPS for value, _ in choices
    ]
    assert sorted(offered) == sorted(
        condition.value
        for condition in FamilyCondition
        if condition is not FamilyCondition.NONE_KNOWN
    )
    assert CONDITION_GROUPS[-1] == (
        "Sonstige",
        [("other", "Andere Erkrankung")],
    )


def test_valid_entry_is_cleaned():
    """Spaces are removed; the age at onset becomes a number."""
    data, errors = check(
        condition="diabetes", designation="  Typ 2 ", onset_age=" 52 "
    )
    assert errors == {}
    assert data.relative is Relative.MOTHER
    assert data.condition is FamilyCondition.DIABETES
    assert (data.designation, data.onset_age) == ("Typ 2", 52)


def test_optional_fields_may_stay_empty():
    """Without addition and age both are None."""
    data, errors = check()
    assert errors == {}
    assert (data.designation, data.onset_age) == (None, None)


@pytest.mark.parametrize(
    ("relative", "condition", "field", "message"),
    [
        ("", "diabetes", "relative", MSG_REQUIRED),
        ("cousin", "diabetes", "relative", MSG_CHOICE),
        ("mother", "", "condition", MSG_REQUIRED),
        ("mother", "flu", "condition", MSG_CHOICE),
        ("mother", "none_known", "condition", MSG_CHOICE),
    ],
)
def test_choices_must_come_from_the_lists(relative, condition, field, message):
    """Relative and disease are chosen from the lists (table 6)."""
    data, errors = check(relative, condition)
    assert data is None
    assert errors[field] == message


def test_other_disease_needs_a_name():
    """Another disease without a name says nothing (GR-40)."""
    _, errors = check(condition="other", designation="  ")
    assert errors == {"designation": MSG_DESIGNATION_REQUIRED}
    data, errors = check(condition="other", designation="Glaukom")
    assert errors == {}
    assert data.designation == "Glaukom"


def test_designation_is_limited():
    """The name or addition has at most 100 characters (table 6)."""
    _, errors = check(designation="x" * 101)
    assert errors == {"designation": "Bitte höchstens 100 Zeichen eingeben."}
    assert check(designation="x" * 100)[1] == {}


@pytest.mark.parametrize("age", ["121", "abc", "-1", "1,5", "٣", "1000"])
def test_age_at_onset_is_checked(age):
    """Whole years from 0 to 120 (table 6)."""
    assert check(onset_age=age)[1] == {"onset_age": AGE_MESSAGE}


@pytest.mark.parametrize("age", ["0", "120"])
def test_age_limits_are_allowed(age):
    """0 and 120 are the limits."""
    assert check(onset_age=age)[0].onset_age == int(age)


def test_single_person_has_a_disease_once():
    """One active entry per disease of mother or grandmother (GR-40)."""
    taken = [(Relative.MOTHER, FamilyCondition.COLORECTAL_CANCER, None)]
    assert check(taken=taken)[1] == {"condition": MSG_DUPLICATE}
    # An addition does not make it another disease.
    assert check(designation="Rektum", taken=taken)[1] == {
        "condition": MSG_DUPLICATE
    }
    assert check("father", taken=taken)[1] == {}
    assert check(condition="diabetes", taken=taken)[1] == {}


def test_siblings_may_have_the_same_disease():
    """Two sisters with breast cancer are two persons (GR-40)."""
    taken = [(Relative.SISTER, FamilyCondition.BREAST_CANCER, None)]
    assert check("sister", "breast_cancer", taken=taken)[1] == {}


def test_other_diseases_are_told_apart_by_name():
    """Another disease counts once per name, in any case."""
    taken = [(Relative.FATHER, FamilyCondition.OTHER, "Glaukom")]
    duplicate = check("father", "other", designation="glaukom", taken=taken)
    assert duplicate[1] == {"condition": MSG_DUPLICATE}
    other = check("father", "other", designation="Gicht", taken=taken)
    assert other[1] == {}


def test_condition_text():
    """The name of another disease stands alone; additions in brackets."""
    assert condition_text(FamilyCondition.OTHER, "Glaukom") == "Glaukom"
    assert (
        condition_text(FamilyCondition.DIABETES, "Typ 2")
        == "Diabetes mellitus (Typ 2)"
    )
    assert condition_text(FamilyCondition.STROKE, None) == "Schlaganfall"
    assert condition_text(FamilyCondition.NONE_KNOWN, None) == "keine bekannt"


def test_first_degree_comes_first():
    """Order: "keine bekannt", first degree, relative, disease, key."""
    entries = [
        (Relative.MATERNAL_GRANDMOTHER, FamilyCondition.BREAST_CANCER, 1),
        (Relative.FATHER, FamilyCondition.STROKE, 2),
        (Relative.MOTHER, FamilyCondition.MELANOMA, 3),
        (Relative.MOTHER, FamilyCondition.HYPERTENSION, 4),
        (None, FamilyCondition.NONE_KNOWN, 5),
    ]
    ordered = sorted(entries, key=lambda entry: entry_order(*entry))
    assert [entry[2] for entry in ordered] == [5, 4, 3, 2, 1]

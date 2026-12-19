"""Tests of the comparison after a rejected save (GR-08, spec. 3.3)."""

from praxisrecall.web.conflicts import EMPTY, Difference, differences

FIELDS = [
    {"name": "substance", "label": "Wirkstoff"},
    {"name": "dosage", "label": "Dosierung"},
    {
        "name": "prescribed_by",
        "label": "Verordnet von",
        "options": [("3", "Dr. Sabine Keller"), ("4", "Dr. Jonas Brandt")],
        "required": False,
    },
    {"name": "note", "label": "Hinweis", "multiline": True},
]
STORED = {
    "substance": "Metformin",
    "dosage": "1000 mg",
    "prescribed_by": "3",
    "note": "nach dem Essen\nmit Wasser",
}


def test_matching_input_gives_no_difference():
    """Equal values, blanks and Windows line breaks are no difference."""
    entered = {
        **STORED,
        "dosage": " 1000 mg ",
        "note": "nach dem Essen\r\nmit Wasser",
    }
    assert differences(FIELDS, STORED, entered) == []


def test_differing_fields_appear_in_the_order_of_the_form():
    """Only differing fields are listed, as label and both values."""
    entered = {**STORED, "note": "zum Frühstück", "dosage": "500 mg"}
    assert differences(FIELDS, STORED, entered) == [
        Difference("dosage", "Dosierung", "1000 mg", "500 mg"),
        Difference(
            "note", "Hinweis", "nach dem Essen\nmit Wasser", "zum Frühstück"
        ),
    ]


def test_selections_show_their_labels_and_empty_values_a_dash():
    """A selection shows its label; an empty value shows a dash."""
    entered = {**STORED, "prescribed_by": "4"}
    [row] = differences(FIELDS, STORED, entered)
    assert (row.current, row.entered) == (
        "Dr. Sabine Keller",
        "Dr. Jonas Brandt",
    )
    [row] = differences(FIELDS, STORED, {**STORED, "prescribed_by": ""})
    assert (row.current, row.entered) == ("Dr. Sabine Keller", EMPTY)
    assert EMPTY == "–"


def test_unknown_selection_value_is_shown_as_it_is():
    """A value outside the options is not hidden behind a label."""
    [row] = differences(FIELDS, STORED, {**STORED, "prescribed_by": "9"})
    assert row.entered == "9"


def test_grouped_selections_show_their_labels():
    """Options in groups are found as well (family history, US-25)."""
    fields = [
        {
            "name": "relative",
            "label": "Verwandtschaft",
            "groups": [
                ("Verwandte 1. Grades", [("mother", "Mutter")]),
                ("Verwandte 2. Grades", [("grandmother", "Großmutter")]),
            ],
        }
    ]
    [row] = differences(
        fields, {"relative": "mother"}, {"relative": "grandmother"}
    )
    assert (row.label, row.current, row.entered) == (
        "Verwandtschaft",
        "Mutter",
        "Großmutter",
    )


def test_check_boxes_show_yes_or_no():
    """Check boxes compare stored flags with submitted marks."""
    fields = [{"name": "active", "label": "Konto aktiv", "check": True}]
    assert differences(fields, {"active": True}, {"active": "1"}) == []
    [row] = differences(fields, {"active": True}, {"active": False})
    assert (row.current, row.entered) == ("ja", "nein")
    [row] = differences(fields, {"active": ""}, {"active": "1"})
    assert (row.current, row.entered) == ("nein", "ja")


def test_values_without_description_are_ignored():
    """Hidden fields such as the version are not compared."""
    entered = {**STORED, "version": "7"}
    assert differences(FIELDS, {**STORED, "version": "8"}, entered) == []


def test_missing_values_count_as_empty():
    """A field missing in the submitted form counts as empty."""
    rows = differences(FIELDS, STORED, {"substance": "Metformin"})
    assert [row.name for row in rows] == ["dosage", "prescribed_by", "note"]
    assert {row.entered for row in rows} == {EMPTY}

"""
Comparison of a rejected save with the stored state (GR-08).

If another person changed an entry after the form was opened, saving is
rejected and the form shows the current state again. Next to it the
dialog lists every field in which the current state differs from the
own input, so that the change can be adopted or adjusted deliberately
(specification, section 3.3).
"""

from dataclasses import dataclass

#: Text of an empty value, as in the change history.
EMPTY = "–"


@dataclass(frozen=True)
class Difference:
    """
    Field in which the current state differs from the own input.

    attributes:
    - name: name of the form field
    - label: German name of the field
    - current: stored value as text, "–" if empty
    - entered: own input as text, "–" if empty
    """

    name: str
    label: str
    current: str
    entered: str


def _normalized(value) -> str:
    """
    Bring a form value into a form that can be compared.

    input arguments:
    - value: value of a form field (str, bool for check boxes, or None)
    dependencies:
    - none
    output arguments:
    Text without surrounding blanks and with uniform line breaks; "1"
    for a set check box, "" for an empty value
    """
    if isinstance(value, bool):
        return "1" if value else ""
    if value is None:
        return ""
    return str(value).replace("\r\n", "\n").strip()


def _text(field: dict, value: str) -> str:
    """
    Show a compared value as German text.

    input arguments:
    - field: description of the form field
    - value: normalized value
    dependencies:
    - none
    output arguments:
    "ja" or "nein" for check boxes, the label of a selection, "–" for an
    empty value, otherwise the value itself
    """
    if field.get("check"):
        return "ja" if value else "nein"
    if not value:
        return EMPTY
    choices = dict(field.get("options") or [])
    for _, group in field.get("groups") or []:
        choices.update(group)
    return choices.get(value, value)


def differences(fields, current, entered) -> list[Difference]:
    """
    Compare the current state with the own input field by field.

    input arguments:
    - fields: descriptions of the form fields with name and label;
      selection fields also with options or groups, check boxes with
      check set to True
    - current: stored values per field, as the form shows them
    - entered: values per field of the rejected save
    dependencies:
    - _normalized, _text
    output arguments:
    Differing fields in the order of the descriptions (list); empty if
    the current state already matches the own input
    """
    found = []
    for field in fields:
        name = field["name"]
        stored = _normalized(current.get(name))
        own = _normalized(entered.get(name))
        if stored != own:
            found.append(
                Difference(
                    name,
                    field["label"],
                    _text(field, stored),
                    _text(field, own),
                )
            )
    return found

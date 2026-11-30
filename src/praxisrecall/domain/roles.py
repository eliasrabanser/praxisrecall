"""
Roles of the practice staff (glossary: Rolle).

Every user account has exactly one role. The role determines the
permissions according to the permission matrix (requirements document,
table 7; NFA-02).
"""

from enum import StrEnum


class Role(StrEnum):
    """
    Role of a user account.

    The values are stored in the database, the labels are shown to the
    users (glossary: Ärzt:in, MFA, Administration).
    """

    DOCTOR = "doctor"
    MEDICAL_ASSISTANT = "medical_assistant"
    ADMINISTRATION = "administration"

    @property
    def label(self) -> str:
        """Return the German name of the role as used in the glossary."""
        return _LABELS[self]


_LABELS = {
    Role.DOCTOR: "Ärzt:in",
    Role.MEDICAL_ASSISTANT: "MFA",
    Role.ADMINISTRATION: "Administration",
}

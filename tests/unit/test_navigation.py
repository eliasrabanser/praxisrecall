"""Tests of the areas of the navigation and their keys (Ä-05, AE-38)."""

from praxisrecall.domain.accounts import SessionUser
from praxisrecall.domain.roles import Role
from praxisrecall.web.navigation import navigation_for

#: Keys of the practice staff as in the mock-ups of phase 1.
PRACTICE_KEYS = {
    "Heute": "H",
    "Patient:innen": "P",
    "Kalender": "K",
    "Fälligkeiten": "F",
}


def person(role: Role) -> SessionUser:
    """Return a logged-in person of a role."""
    return SessionUser(1, "test.person", "Test Person", role, False)


def keys_of(role: Role) -> dict[str, str]:
    """Return the key of every area the role sees, by area."""
    return {item.label: item.key for item in navigation_for(person(role))}


def test_every_area_has_a_key_of_its_own():
    """One capital letter per area, none twice within a role."""
    for role in Role:
        keys = list(keys_of(role).values())
        assert len(keys) == len(set(keys)), role
        assert all(len(key) == 1 and key.isupper() for key in keys), role


def test_keys_of_the_mock_ups_and_of_the_backup():
    """H, P, K, F for the practice; B, R, Z and D for the administration."""
    assert keys_of(Role.DOCTOR) == PRACTICE_KEYS
    assert keys_of(Role.MEDICAL_ASSISTANT) == PRACTICE_KEYS
    assert keys_of(Role.ADMINISTRATION) == {
        "Heute": "H",
        "Benutzer": "B",
        "Recall-Regeln": "R",
        "Zugriffsprotokoll": "Z",
        "Datensicherung": "D",
    }


def test_shortcuts_are_on_unless_switched_off():
    """A person without own setting keeps the shortcuts (Ä-05)."""
    assert person(Role.DOCTOR).shortcuts_enabled

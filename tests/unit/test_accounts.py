"""Tests of the account and session rules (US-01, NFA-05, D11)."""

from datetime import datetime, timedelta

from praxisrecall.domain.accounts import (
    LOCK_DURATION,
    display_name_for,
    is_locked,
    normalize_username,
    password_problems,
    person_name_problems,
    register_failed_attempt,
    removes_last_administrator,
    session_expired,
    split_display_name,
    unique_username,
    username_for,
)

NOW = datetime(2026, 12, 1, 8, 0)


def test_four_failed_attempts_do_not_lock():
    """The account stays open below five failed attempts."""
    assert register_failed_attempt(3, NOW) == (4, None)


def test_fifth_failed_attempt_locks_for_15_minutes():
    """The fifth failure locks the account and resets the counter."""
    assert register_failed_attempt(4, NOW) == (0, NOW + LOCK_DURATION)


def test_lock_ends_after_15_minutes():
    """A lock lasts until its end and not longer."""
    locked_until = NOW + timedelta(minutes=15)
    assert is_locked(locked_until, NOW + timedelta(minutes=14, seconds=59))
    assert not is_locked(locked_until, locked_until)
    assert not is_locked(None, NOW)


def test_session_ends_after_15_minutes_of_inactivity():
    """Sessions expire after exactly 15 minutes without activity."""
    assert not session_expired(NOW, NOW + timedelta(minutes=14, seconds=59))
    assert session_expired(NOW, NOW + timedelta(minutes=15))


def test_password_needs_12_characters():
    """Short passwords are rejected with the message of table 6."""
    assert password_problems("Kurz-1", "laura.weber") == [
        "Das Passwort muss mindestens 12 Zeichen lang sein."
    ]


def test_passphrases_with_spaces_and_umlauts_are_valid():
    """Long passphrases need no special character classes (AE-17)."""
    assert (
        password_problems("kaffee am morgen in der praxis", "laura.weber")
        == []
    )
    assert password_problems("Grüße aus der Praxis", "laura.weber") == []


def test_password_must_differ_from_user_name():
    """A password equal to the user name is rejected."""
    problems = password_problems("Lange-Benutzerin-1", "lange-benutzerin-1")
    assert problems == [
        "Das Passwort darf nicht dem Benutzernamen entsprechen."
    ]


def test_valid_password_has_no_problems():
    """A long password that differs from the user name is accepted."""
    assert password_problems("Sicheres-Passwort-1", "laura.weber") == []


def test_user_names_are_compared_without_case_and_spaces():
    """User names are stored trimmed and in lower case."""
    assert normalize_username("  Sabine.Keller ") == "sabine.keller"


def test_login_accepts_upper_case_and_umlauts():
    """Jürgen.Müller finds the account juergen.mueller (Ä-28)."""
    assert normalize_username(" Jürgen.Müller ") == "juergen.mueller"
    assert normalize_username("Weiß") == "weiss"


def test_user_name_is_first_and_last_name():
    """User names follow vorname.nachname in simple letters (Ä-28)."""
    assert username_for("Sabine", "Keller") == "sabine.keller"
    assert username_for("Jürgen", "Müller-Schmidt") == (
        "juergen.mueller-schmidt"
    )
    assert username_for("Anna Lena", "von Berg") == "anna-lena.von-berg"
    assert username_for("Zoë", "O'Neill") == "zoe.oneill"
    assert username_for("İlkay", "Gündoğan") == "ilkay.guendogan"
    assert username_for("Søren", "Kierkegaard") == "soeren.kierkegaard"
    assert len(username_for("A" * 60, "B" * 60)) == 60


def test_taken_user_name_gets_the_next_free_number():
    """A second Laura Weber becomes laura.weber2, a third laura.weber3."""
    assert unique_username("laura.weber", set()) == "laura.weber"
    assert unique_username("laura.weber", {"laura.weber"}) == "laura.weber2"
    taken = {"laura.weber", "laura.weber2"}
    assert unique_username("laura.weber", taken) == "laura.weber3"


def test_display_name_joins_title_first_and_last_name():
    """The title is optional and comes first."""
    assert display_name_for("Dr.", "Sabine", "Keller") == "Dr. Sabine Keller"
    assert display_name_for(None, " Laura ", "Weber ") == "Laura Weber"


def test_former_names_are_split_for_the_update():
    """Title and last word are recognized (schema version 9)."""
    assert split_display_name("Dr. Sabine Keller") == (
        "Dr.",
        "Sabine",
        "Keller",
    )
    assert split_display_name("Anna Maria Weber-Schulz") == (
        None,
        "Anna Maria",
        "Weber-Schulz",
    )
    assert split_display_name("Praxis") == (None, "Praxis", "")


def test_names_are_required_and_the_title_is_offered():
    """First and last name are mandatory; only offered titles (D11)."""
    assert person_name_problems(None, "Anna", "Meier") == {}
    assert person_name_problems("Dr.", "Anna", "Meier") == {}
    errors = person_name_problems("Prof.", " ", "M3ier")
    assert errors == {
        "title": "Bitte einen Titel aus der Liste wählen.",
        "first_name": "Bitte dieses Feld ausfüllen.",
        "last_name": "Bitte einen gültigen Namen eingeben.",
    }


def test_last_active_administrator_must_remain():
    """A change may not remove the last active administrator (GR-25)."""
    assert removes_last_administrator(True, False, 0)
    assert not removes_last_administrator(True, False, 1)
    assert not removes_last_administrator(True, True, 0)
    assert not removes_last_administrator(False, False, 0)

"""Tests of the account and session rules (US-01, NFA-05, D11)."""

from datetime import datetime, timedelta

from praxisrecall.domain.accounts import (
    LOCK_DURATION,
    display_name_problems,
    is_locked,
    normalize_username,
    password_problems,
    register_failed_attempt,
    removes_last_administrator,
    session_expired,
    username_problems,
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
    assert password_problems("Kurz-1", "weber") == [
        "Das Passwort muss mindestens 12 Zeichen lang sein."
    ]


def test_passphrases_with_spaces_and_umlauts_are_valid():
    """Long passphrases need no special character classes (AE-17)."""
    assert password_problems("kaffee am morgen in der praxis", "weber") == []
    assert password_problems("Grüße aus der Praxis", "weber") == []


def test_password_must_differ_from_user_name():
    """A password equal to the user name is rejected."""
    problems = password_problems("Lange-Benutzerin-1", "lange-benutzerin-1")
    assert problems == [
        "Das Passwort darf nicht dem Benutzernamen entsprechen."
    ]


def test_valid_password_has_no_problems():
    """A long password that differs from the user name is accepted."""
    assert password_problems("Sicheres-Passwort-1", "weber") == []


def test_user_names_are_compared_without_case_and_spaces():
    """User names are stored trimmed and in lower case."""
    assert normalize_username("  Keller ") == "keller"


def test_user_names_follow_the_rules_of_d11():
    """User names have 3 to 60 simple characters."""
    assert username_problems("anna.meier") == []
    assert username_problems("") == ["Bitte dieses Feld ausfüllen."]
    assert username_problems("ab")
    assert username_problems("jürgen")


def test_display_name_is_required_and_limited():
    """The name is mandatory and has at most 200 characters."""
    assert display_name_problems("Anna Meier") == []
    assert display_name_problems("   ") == ["Bitte dieses Feld ausfüllen."]
    assert display_name_problems("x" * 201)


def test_last_active_administrator_must_remain():
    """A change may not remove the last active administrator (GR-25)."""
    assert removes_last_administrator(True, False, 0)
    assert not removes_last_administrator(True, False, 1)
    assert not removes_last_administrator(True, True, 0)
    assert not removes_last_administrator(False, False, 0)

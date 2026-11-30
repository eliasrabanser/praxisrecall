"""Tests of the exceptions for violated business rules."""

from praxisrecall.domain.errors import (
    ConcurrentModificationError,
    ConflictError,
    DomainError,
    ValidationError,
)


def test_domain_errors_carry_german_default_messages():
    """Without own text the exceptions use German default messages."""
    assert "anderen Person" in ConcurrentModificationError().message
    assert "Konflikt" in ConflictError().message
    assert str(DomainError()) == "Die Aktion ist nicht zulässig."


def test_own_message_replaces_default_message():
    """An own message replaces the default message."""
    error = ConflictError("Überschneidung mit „Kontrolle“, 08:40 Uhr.")
    assert error.message == "Überschneidung mit „Kontrolle“, 08:40 Uhr."


def test_validation_error_keeps_messages_per_field():
    """Validation errors report a message per input field (NFA-12)."""
    error = ValidationError({"geburtsdatum": "Bitte ein Datum eingeben."})
    assert error.field_errors == {"geburtsdatum": "Bitte ein Datum eingeben."}
    assert error.message == "Bitte die markierten Eingaben prüfen."

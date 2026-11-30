"""
Exceptions for violated business rules.

Services raise these exceptions; the web layer shows their messages to
the users. The messages are therefore written in German and name the
possible correction (NFA-12).
"""

from collections.abc import Mapping


class DomainError(Exception):
    """
    Base class of all violations of business rules.

    attributes:
    - message: German message shown to the users
    """

    default_message = "Die Aktion ist nicht zulässig."

    def __init__(self, message: str | None = None) -> None:
        """
        Create the exception with a message for the users.

        input arguments:
        - message: German message; the default message if None
        dependencies:
        - none
        output arguments:
        none
        """
        self.message = message or self.default_message
        super().__init__(self.message)


class ValidationError(DomainError):
    """
    Invalid input data, reported per input field (NFA-12).

    attributes:
    - field_errors: German message per field name
    """

    default_message = "Bitte die markierten Eingaben prüfen."

    def __init__(
        self,
        field_errors: Mapping[str, str],
        message: str | None = None,
    ) -> None:
        """
        Create the exception with the messages of the invalid fields.

        input arguments:
        - field_errors: German message per field name
        - message: overall message; the default message if None
        dependencies:
        - none
        output arguments:
        none
        """
        super().__init__(message)
        self.field_errors = dict(field_errors)


class ConflictError(DomainError):
    """A change contradicts existing data, e.g. an overlap (GR-16)."""

    default_message = (
        "Die Aktion steht im Konflikt mit bereits gespeicherten Daten."
    )


class ConcurrentModificationError(DomainError):
    """Another person changed the entry in the meantime (GR-08)."""

    default_message = (
        "Der Eintrag wurde zwischenzeitlich von einer anderen Person "
        "geändert. Bitte den aktuellen Stand prüfen und die Änderung "
        "erneut speichern."
    )


class NotFoundError(DomainError):
    """A requested entry does not exist."""

    default_message = "Der Eintrag wurde nicht gefunden."

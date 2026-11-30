"""
Template filters for the German display of values.

Dates are shown as DD.MM.YYYY and times with "Uhr", as specified for
the input fields in the specification (section 6.3).
"""

from datetime import datetime

from flask import Flask

from praxisrecall.domain.clock import to_local


def format_local_datetime(timestamp: datetime | None) -> str:
    """
    Format a stored UTC point in time as local German date and time.

    input arguments:
    - timestamp: point in time in UTC without time zone, or None
    dependencies:
    - to_local
    output arguments:
    Text such as "29.11.2026, 14:05 Uhr", or "-" without value
    """
    if timestamp is None:
        return "-"
    return to_local(timestamp).strftime("%d.%m.%Y, %H:%M Uhr")


def register_filters(app: Flask) -> None:
    """
    Register the template filters of PraxisRecall.

    input arguments:
    - app: Flask application
    dependencies:
    - format_local_datetime
    output arguments:
    none
    """
    app.add_template_filter(format_local_datetime, "local_datetime")

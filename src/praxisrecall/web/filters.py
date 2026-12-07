"""
Template filters for the German display of values.

Dates are shown as DD.MM.YYYY and times with "Uhr", as specified for
the input fields in the specification (section 6.3).
"""

from datetime import date, datetime

from flask import Flask

from praxisrecall.domain.clock import to_local

_KILOBYTE = 1024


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


def format_local_timestamp(timestamp: datetime) -> str:
    """
    Format a stored UTC point in time with seconds (access protocol).

    input arguments:
    - timestamp: point in time in UTC without time zone
    dependencies:
    - to_local
    output arguments:
    Text such as "29.11.2026, 14:05:09 Uhr"
    """
    return to_local(timestamp).strftime("%d.%m.%Y, %H:%M:%S Uhr")


def format_decimal(value, places: int = 1, trim: bool = False, empty="–"):
    """
    Format a measured value with a decimal comma (US-09).

    input arguments:
    - value: number, or None
    - places: decimal places
    - trim: True to omit the decimals of whole numbers
    - empty: text for missing values
    dependencies:
    - none
    output arguments:
    Text such as "81,5" or "168"
    """
    if value is None:
        return empty
    number = float(value)
    if trim and number == int(number):
        return str(int(number))
    return f"{number:.{places}f}".replace(".", ",")


def format_local_date(timestamp: datetime) -> str:
    """
    Format a stored UTC point in time as local day (TT.MM.JJJJ).

    input arguments:
    - timestamp: point in time in UTC without time zone
    dependencies:
    - to_local
    output arguments:
    Text such as "04.11.2026"
    """
    return to_local(timestamp).strftime("%d.%m.%Y")


def format_date(day: date) -> str:
    """
    Format a calendar day as TT.MM.JJJJ (specification, table 6).

    input arguments:
    - day: calendar day
    dependencies:
    - none
    output arguments:
    Text such as "12.04.1968"
    """
    return day.strftime("%d.%m.%Y")


_WEEKDAYS = (
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
)
_MONTHS = (
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
)


def format_long_date(timestamp: datetime) -> str:
    """
    Format a stored UTC point in time as long German date.

    input arguments:
    - timestamp: point in time in UTC without time zone
    dependencies:
    - to_local
    output arguments:
    Text such as "Montag, 30. November 2026"
    """
    local = to_local(timestamp)
    weekday = _WEEKDAYS[local.weekday()]
    return f"{weekday}, {local.day}. {_MONTHS[local.month - 1]} {local.year}"


def format_day_long(day: date) -> str:
    """
    Format a local calendar day as long German date (calendar).

    input arguments:
    - day: local day or local point in time without time zone
    dependencies:
    - none
    output arguments:
    Text such as "Mittwoch, 2. Dezember 2026"
    """
    weekday = _WEEKDAYS[day.weekday()]
    return f"{weekday}, {day.day}. {_MONTHS[day.month - 1]} {day.year}"


def format_day_month(day: date) -> str:
    """
    Format a local calendar day without weekday.

    input arguments:
    - day: local day
    dependencies:
    - none
    output arguments:
    Text such as "30. November 2026"
    """
    return f"{day.day}. {_MONTHS[day.month - 1]} {day.year}"


def format_day_short(day: date) -> str:
    """
    Format a local calendar day for column headers of the calendar.

    input arguments:
    - day: local day or local point in time without time zone
    dependencies:
    - none
    output arguments:
    Text such as "Mi 02.12."
    """
    return f"{_WEEKDAYS[day.weekday()][:2]} {day:%d.%m.}"


def format_time(moment: datetime) -> str:
    """
    Format a local time of day as HH:MM.

    input arguments:
    - moment: local time or point in time
    dependencies:
    - none
    output arguments:
    Text such as "09:05"
    """
    return moment.strftime("%H:%M")


def format_datetime(moment: datetime) -> str:
    """
    Format a local point in time with seconds, e.g. of a backup (D14).

    input arguments:
    - moment: local point in time without time zone
    dependencies:
    - none
    output arguments:
    Text such as "07.12.2026, 14:30:12 Uhr"
    """
    return moment.strftime("%d.%m.%Y, %H:%M:%S Uhr")


def format_size(size: int) -> str:
    """
    Format the size of a file with a decimal comma (D14).

    input arguments:
    - size: size in bytes
    dependencies:
    - none
    output arguments:
    Text such as "512 Byte", "850 KB" or "4,2 MB"
    """
    if size < _KILOBYTE:
        return f"{size} Byte"
    if size < _KILOBYTE * _KILOBYTE:
        return f"{size / _KILOBYTE:.0f} KB"
    return f"{size / (_KILOBYTE * _KILOBYTE):.1f} MB".replace(".", ",")


def register_filters(app: Flask) -> None:
    """
    Register the template filters of PraxisRecall.

    input arguments:
    - app: Flask application
    dependencies:
    - format_local_datetime, format_long_date, format_local_timestamp,
      format_date, format_decimal, format_local_date, format_datetime,
      format_size
    output arguments:
    none
    """
    app.add_template_filter(format_local_datetime, "local_datetime")
    app.add_template_filter(format_long_date, "long_date")
    app.add_template_filter(format_local_timestamp, "local_timestamp")
    app.add_template_filter(format_date, "date_de")
    app.add_template_filter(format_decimal, "decimal_de")
    app.add_template_filter(format_local_date, "local_date")
    app.add_template_filter(format_day_long, "day_long")
    app.add_template_filter(format_day_month, "day_month")
    app.add_template_filter(format_day_short, "day_short")
    app.add_template_filter(format_time, "hhmm")
    app.add_template_filter(format_datetime, "datetime_de")
    app.add_template_filter(format_size, "size_de")

"""
Time functions of PraxisRecall.

The database stores points in time as UTC without time zone. For the
display they are converted to the local time of the server, which also
yields the correct offset for winter and summer time.
"""

from datetime import UTC, date, datetime, time


def utc_now() -> datetime:
    """
    Return the current point in time in the storage format.

    input arguments:
    - none
    dependencies:
    - none
    output arguments:
    Current time as UTC without time zone information (datetime)
    """
    return datetime.now(UTC).replace(tzinfo=None)


def to_local(timestamp: datetime) -> datetime:
    """
    Convert a stored UTC point in time into the local server time.

    input arguments:
    - timestamp: point in time in UTC without time zone information
    dependencies:
    - none
    output arguments:
    Local time with time zone offset (datetime)
    """
    return timestamp.replace(tzinfo=UTC).astimezone()


def local_day_start(day: date) -> datetime:
    """
    Return the start of a local calendar day in the storage format.

    input arguments:
    - day: calendar day in the local time of the server
    dependencies:
    - none
    output arguments:
    Local midnight of the day as UTC without time zone (datetime)
    """
    local_midnight = datetime.combine(day, time.min).astimezone()
    return local_midnight.astimezone(UTC).replace(tzinfo=None)


def local_to_utc(moment: datetime) -> datetime:
    """
    Convert a local point in time into the storage format.

    input arguments:
    - moment: local point in time without time zone
    dependencies:
    - none
    output arguments:
    The point in time in UTC without time zone (datetime)
    """
    return moment.astimezone().astimezone(UTC).replace(tzinfo=None)

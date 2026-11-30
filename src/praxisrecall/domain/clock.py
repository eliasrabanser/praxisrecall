"""
Time functions of PraxisRecall.

The database stores points in time as UTC without time zone. For the
display they are converted to the local time of the server, which also
yields the correct offset for winter and summer time.
"""

from datetime import UTC, datetime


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

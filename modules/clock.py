"""One place that knows the time, so tests can simulate Day 7 without waiting a week."""
import datetime as dt
from zoneinfo import ZoneInfo

_offset = dt.timedelta(0)       # tests (and demos) may shift the clock


def now() -> dt.datetime:
    """Timezone-aware current time in UTC."""
    return dt.datetime.now(dt.timezone.utc) + _offset


def utcnow() -> dt.datetime:
    """Naive UTC time, the form stored in the database."""
    return now().replace(tzinfo=None)


def set_offset(delta: dt.timedelta) -> None:
    global _offset
    _offset = delta


def local_date(tz_name: str) -> dt.date:
    return now().astimezone(ZoneInfo(tz_name)).date()


def to_utc_naive(local_dt: dt.datetime, tz_name: str) -> dt.datetime:
    """A naive local wall-clock time in tz_name -> naive UTC."""
    return local_dt.replace(tzinfo=ZoneInfo(tz_name)).astimezone(dt.timezone.utc).replace(tzinfo=None)


def valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except Exception:
        return False

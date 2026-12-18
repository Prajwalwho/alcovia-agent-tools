from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))  # fixed offset: no tz database needed on Windows


def parse_dt(value: str) -> datetime:
    """ISO 8601 string -> timezone-aware datetime. Raises ValueError if invalid or naive."""
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("datetime must include a timezone offset")
    return dt


def to_ist_iso(dt: datetime) -> str:
    return dt.astimezone(IST).isoformat()
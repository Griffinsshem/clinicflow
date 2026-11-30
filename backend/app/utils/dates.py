from datetime import date, datetime, time, timedelta, timezone

MAX_OFFSET_MINUTES = 14 * 60


def parse_offset(offset_minutes: str | int | None) -> int:
    """
    The caller's UTC offset in minutes (the frontend sends `tz_offset`).
    Missing, malformed or impossible values fall back to UTC.
    """
    try:
        offset = int(offset_minutes) if offset_minutes is not None else 0
    except (TypeError, ValueError):
        return 0
    return offset if abs(offset) <= MAX_OFFSET_MINUTES else 0


def clinic_today(offset_minutes: str | int | None) -> date:
    """Today's date in the caller's timezone."""
    offset = parse_offset(offset_minutes)
    return (datetime.now(timezone.utc) + timedelta(minutes=offset)).date()


def clinic_day_start(offset_minutes: str | int | None) -> datetime:
    """Midnight at the start of today, in the caller's timezone."""
    offset = parse_offset(offset_minutes)
    tz = timezone(timedelta(minutes=offset))
    return datetime.combine(clinic_today(offset), time.min, tzinfo=tz)

"""Pure scheduling math; all deadlines are timezone-aware UTC datetimes."""
from datetime import datetime, timedelta, timezone

def next_aligned(now: datetime, interval_minutes: int) -> datetime:
    """Return next strictly future UTC clock boundary."""
    if now.tzinfo is None or not 1 <= interval_minutes <= 1440 or 1440 % interval_minutes:
        raise ValueError('UTC-aware time and a divisor of 1440 minutes required')
    now = now.astimezone(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elapsed = (now - midnight).total_seconds()
    step = interval_minutes * 60
    return midnight + timedelta(seconds=(int(elapsed // step) + 1) * step)

def next_relative(now: datetime, interval_minutes: int) -> datetime:
    """Return a fresh relative deadline; missed intervals are not replayed."""
    if now.tzinfo is None or not 1 <= interval_minutes <= 1440:
        raise ValueError('Invalid interval or naive time')
    return now.astimezone(timezone.utc) + timedelta(minutes=interval_minutes)

"""Pure override policy and deadline calculations."""
from datetime import datetime, timedelta, timezone
MODES = ('automatic', 'force_on', 'force_off')
def expiration(now: datetime, hours: float | None) -> datetime | None:
    if now.tzinfo is None:
        raise ValueError('Aware datetime required')
    if hours is None:
        return None
    if not 0 < hours <= 168:
        raise ValueError('Hours must be between 0 and 168')
    return now.astimezone(timezone.utc) + timedelta(hours=hours)
def effective_mode(mode: str, expires: datetime | None, now: datetime) -> str:
    if mode not in MODES:
        raise ValueError('Invalid override mode')
    if expires is not None and expires <= now:
        return 'automatic'
    return mode

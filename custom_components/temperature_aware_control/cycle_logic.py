"""Pure timed-cycle decisions. All times are aware UTC datetimes."""
from datetime import datetime, timedelta, timezone

def deadline_for(started: datetime, minutes: int) -> datetime:
    if started.tzinfo is None or not isinstance(minutes, int) or isinstance(minutes, bool) or not 0 < minutes <= 1440:
        raise ValueError('Invalid cycle start or duration')
    return started.astimezone(timezone.utc) + timedelta(minutes=minutes)

def recovery_action(deadline: datetime | None, now: datetime) -> str:
    """Return resume, expire, or idle; no new cycle on restart."""
    if now.tzinfo is None:
        raise ValueError('Aware time required')
    if deadline is None:
        return 'idle'
    if deadline.tzinfo is None:
        raise ValueError('Aware deadline required')
    return 'resume' if deadline > now else 'expire'

def should_start(duration: int | None, running: bool, enabled: bool) -> bool:
    """A sensor update alone must not start a cycle."""
    return enabled and not running and duration is not None and duration > 0

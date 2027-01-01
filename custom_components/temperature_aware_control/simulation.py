"""Ephemeral, per-controller sensor-failure simulation policy."""
from datetime import datetime, timedelta, timezone
MODES = ('normal', 'primary_failed', 'backup_failed', 'both_failed')
def masked(mode: str, source: str) -> bool:
    if mode not in MODES or source not in ('primary','backup'):
        raise ValueError('Invalid simulation mode/source')
    return mode == 'both_failed' or mode == f'{source}_failed'
def expires_at(now: datetime, minutes: int = 10) -> datetime:
    if now.tzinfo is None or not 1 <= minutes <= 60:
        raise ValueError('Invalid expiration')
    return now.astimezone(timezone.utc) + timedelta(minutes=minutes)

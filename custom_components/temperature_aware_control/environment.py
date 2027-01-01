"""Pure, side-effect-free temperature decision functions.

All internal temperatures are Celsius. Bands use strict 'below' boundaries.
"""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class TemperatureResult:
    source: str | None
    celsius: float | None
    duration_minutes: int | None

def to_celsius(value: object, unit: str | None) -> float | None:
    """Convert a numeric temperature from a recognized unit, else None."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not isfinite(number):
        return None
    if unit in ('°C', 'C'):
        return number
    if unit in ('°F', 'F'):
        return (number - 32.0) * 5.0 / 9.0
    return None

def validate_bands(bands: list[dict]) -> None:
    """Require ascending unique thresholds and one final otherwise band."""
    if not isinstance(bands, list) or not 1 <= len(bands) <= 12:
        raise ValueError('Specify 1 to 12 temperature bands')
    previous = float('-inf')
    for index, band in enumerate(bands):
        if not isinstance(band, dict):
            raise ValueError('Invalid band')
        duration = band.get('duration_minutes')
        if isinstance(duration, bool) or not isinstance(duration, int) or not 0 <= duration <= 1440:
            raise ValueError('Duration must be an integer from 0 to 1440')
        if index == len(bands) - 1:
            if band.get('otherwise') is not True or 'below' in band:
                raise ValueError('Last band must be otherwise')
        else:
            if 'otherwise' in band or isinstance(band.get('below'), bool):
                raise ValueError('Expected threshold band')
            try:
                threshold = float(band['below'])
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError('Invalid threshold') from exc
            if not isfinite(threshold) or threshold <= previous:
                raise ValueError('Thresholds must increase without duplicates')
            previous = threshold

def select_duration(temperature_c: float, bands: list[dict]) -> int:
    """Return duration of first matching band; caller validates bands."""
    for band in bands:
        if band.get('otherwise') or temperature_c < band['below']:
            return band['duration_minutes']
    raise ValueError('Missing otherwise band')

def evaluate(primary: tuple[object, str | None], backup: tuple[object, str | None] | None,
             backup_adjustment_c: float, bands: list[dict]) -> TemperatureResult:
    """Choose primary, then adjusted backup; do not use stale cached readings."""
    primary_c = to_celsius(*primary)
    if primary_c is not None:
        return TemperatureResult('primary', primary_c, select_duration(primary_c, bands))
    if backup is not None:
        backup_c = to_celsius(*backup)
        if backup_c is not None and isfinite(backup_adjustment_c):
            effective = backup_c + backup_adjustment_c
            if isfinite(effective):
                return TemperatureResult('backup', effective, select_duration(effective, bands))
    return TemperatureResult(None, None, None)

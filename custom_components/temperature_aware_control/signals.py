"""Stable dispatcher signal per controller."""
def controller_signal(entry_id: str) -> str:
    return f"temperature_aware_control_{entry_id}_updated"

"""Temperature-Aware Control: event and interval temperature evaluation."""
import logging
from datetime import datetime, timezone
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (async_track_state_change_event,
                                          async_track_point_in_utc_time, async_call_later)
from .const import (DOMAIN, CONF_PRIMARY_SENSOR, CONF_BACKUP_SENSOR,
                    CONF_BACKUP_ADJUSTMENT, CONF_BANDS, DEFAULT_BANDS,
                    CONF_INTERVAL, CONF_ALIGNMENT, CONF_STARTUP_DELAY,
                    DEFAULT_INTERVAL, DEFAULT_ALIGNMENT, DEFAULT_STARTUP_DELAY)
from .environment import evaluate, validate_bands
from .scheduling import next_aligned, next_relative

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Schedule evaluations; this milestone never commands switches."""
    settings = {**entry.data, **entry.options}
    bands = settings.get(CONF_BANDS, DEFAULT_BANDS)
    validate_bands(bands)
    primary = settings[CONF_PRIMARY_SENSOR]
    backup = settings.get(CONF_BACKUP_SENSOR)
    adjustment = float(settings.get(CONF_BACKUP_ADJUSTMENT, 0.0))
    interval = int(settings.get(CONF_INTERVAL, DEFAULT_INTERVAL))
    aligned = bool(settings.get(CONF_ALIGNMENT, DEFAULT_ALIGNMENT))
    startup_delay = int(settings.get(CONF_STARTUP_DELAY, DEFAULT_STARTUP_DELAY))
    if not 1 <= interval <= 1440 or (aligned and 1440 % interval) or not 0 <= startup_delay <= 600:
        raise ValueError('Invalid scheduling configuration')
    hass.data.setdefault(DOMAIN, {})
    timer_cancel = None
    stopped = False

    @callback
    def update(event=None):
        if stopped:
            return
        def reading(entity_id):
            state = hass.states.get(entity_id)
            return (state.state, state.attributes.get('unit_of_measurement')) if state else (None, None)
        result = evaluate(reading(primary), reading(backup) if backup else None, adjustment, bands)
        hass.data[DOMAIN][entry.entry_id] = result
        _LOGGER.debug('Controller %s evaluation: %s', entry.title, result)

    @callback
    def schedule_next():
        nonlocal timer_cancel
        if stopped:
            return
        now = datetime.now(timezone.utc)
        deadline = next_aligned(now, interval) if aligned else next_relative(now, interval)
        timer_cancel = async_track_point_in_utc_time(hass, on_tick, deadline)
        _LOGGER.debug('Controller %s next evaluation at %s', entry.title, deadline)

    @callback
    def on_tick(now):
        nonlocal timer_cancel
        timer_cancel = None
        if stopped:
            return
        update()
        schedule_next()  # Skip missed intervals; never replay historical ticks.

    @callback
    def on_startup(now):
        if stopped:
            return
        update()
        # Clock-aligned schedules remain aligned to wall clock.
        if not aligned:
            if timer_cancel is not None:
                timer_cancel()
            schedule_next()

    @callback
    def cleanup():
        nonlocal stopped, timer_cancel
        stopped = True
        if timer_cancel is not None:
            timer_cancel()
            timer_cancel = None

    # No duplicate schedule registrations for a controller instance.
    entry.async_on_unload(cleanup)
    entities = list(dict.fromkeys([primary] + ([backup] if backup else [])))
    entry.async_on_unload(async_track_state_change_event(hass, entities, update))
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    schedule_next()
    entry.async_on_unload(async_call_later(hass, startup_delay, on_startup))
    return True

async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    entry.async_unload_callbacks()
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True

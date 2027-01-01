"""Temperature-Aware Control: environmental engine integration."""
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from .const import (DOMAIN, CONF_PRIMARY_SENSOR, CONF_BACKUP_SENSOR,
                    CONF_BACKUP_ADJUSTMENT, CONF_BANDS, DEFAULT_BANDS)
from .environment import evaluate, validate_bands

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Observe selected sensors; expose results internally until entity milestone."""
    settings = {**entry.data, **entry.options}
    bands = settings.get(CONF_BANDS, DEFAULT_BANDS)
    validate_bands(bands)
    primary = settings[CONF_PRIMARY_SENSOR]
    backup = settings.get(CONF_BACKUP_SENSOR)
    adjustment = float(settings.get(CONF_BACKUP_ADJUSTMENT, 0.0))

    @callback
    def update(event=None):
        def reading(entity_id):
            state = hass.states.get(entity_id)
            return (state.state, state.attributes.get('unit_of_measurement')) if state else (None, None)
        result = evaluate(reading(primary), reading(backup) if backup else None, adjustment, bands)
        hass.data[DOMAIN][entry.entry_id] = result
        _LOGGER.debug('Controller %s: %s', entry.title, result)

    hass.data.setdefault(DOMAIN, {})
    update()
    entities = list(dict.fromkeys([primary] + ([backup] if backup else [])))
    entry.async_on_unload(async_track_state_change_event(hass, entities, update))
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    return True

async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    entry.async_unload_callbacks()
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True

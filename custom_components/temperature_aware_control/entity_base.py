"""Shared entity identity and periodic refresh for experimental controller entities."""
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_time_interval
from datetime import timedelta
from .const import DOMAIN

class ControllerEntity(Entity):
    _attr_has_entity_name = True
    def __init__(self, entry, key, label):
        self.entry = entry
        self.key = key
        self._attr_unique_id = f'{entry.entry_id}_{key}'
        self._attr_name = f'{entry.title} {label}'

    @property
    def record(self):
        return self.hass.data.get(DOMAIN, {}).get(self.entry.entry_id, {})

    @property
    def cycle(self):
        return self.record.get('cycle')

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        # A single refresh callback per entity is temporary; replace with dispatcher in later release.
        self.async_on_remove(async_track_time_interval(self.hass, self._refresh, timedelta(seconds=5)))

    def _refresh(self, now):
        self.async_write_ha_state()

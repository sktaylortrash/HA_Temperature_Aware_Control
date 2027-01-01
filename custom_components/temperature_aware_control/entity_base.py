"""Shared entity identity and periodic refresh for experimental controller entities."""
from homeassistant.helpers.entity import Entity
from homeassistant.core import callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from .signals import controller_signal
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
        self.async_on_remove(async_dispatcher_connect(self.hass, controller_signal(self.entry.entry_id), self._refresh))

    @callback
    def _refresh(self):
        self.async_write_ha_state()

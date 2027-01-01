"""Interactive override mode selection."""
from homeassistant.components.select import SelectEntity
from .entity_base import ControllerEntity

class ControllerOverrideSelect(ControllerEntity, SelectEntity):
    _attr_options = ['automatic','force_on','force_off']
    def __init__(self, entry):
        super().__init__(entry,'override_mode','Override mode')

    @property
    def available(self):
        return self.cycle is not None

    @property
    def current_option(self):
        return self.cycle.override_mode if self.cycle else None

    async def async_select_option(self, option):
        if not self.cycle or option not in self.options:
            raise ValueError('Invalid override option')
        hours = self.record.get('override_hours',1.0) if option != 'automatic' else None
        await self.cycle.async_set_override(option, hours)
        self.async_write_ha_state()

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ControllerOverrideSelect(entry)])

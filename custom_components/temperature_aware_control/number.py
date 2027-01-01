"""Duration setting for subsequent override selections."""
from homeassistant.components.number import NumberEntity, NumberMode
from .entity_base import ControllerEntity

class ControllerOverrideHours(ControllerEntity, NumberEntity):
    _attr_native_min_value = 0.5
    _attr_native_max_value = 168
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = 'h'
    _attr_mode = NumberMode.BOX
    def __init__(self, entry):
        super().__init__(entry,'override_hours','Override duration')

    @property
    def available(self):
        return self.cycle is not None

    @property
    def native_value(self):
        return self.record.get('override_hours',1.0)

    async def async_set_native_value(self, value):
        self.record['override_hours'] = float(value)
        self.async_write_ha_state()

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ControllerOverrideHours(entry)])

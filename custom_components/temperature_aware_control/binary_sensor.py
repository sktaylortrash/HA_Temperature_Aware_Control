"""Controller fault indicator."""
from homeassistant.components.binary_sensor import BinarySensorEntity
from .entity_base import ControllerEntity

class ControllerFault(ControllerEntity, BinarySensorEntity):
    def __init__(self, entry):
        super().__init__(entry,'fault','Fault')
        self._attr_device_class = 'problem'

    @property
    def is_on(self):
        return self.cycle is not None and self.cycle.state == 'fault'

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ControllerFault(entry)])

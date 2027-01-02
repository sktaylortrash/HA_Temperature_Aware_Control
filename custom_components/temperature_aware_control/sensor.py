"""Read-only controller diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity
from .entity_base import ControllerEntity

LABELS = {
    'diagnostic_status':'Diagnostic status', 'diagnostic_result':'Diagnostic result',
    'status':'Status', 'temperature':'Effective temperature', 'source':'Temperature source',
    'duration':'Selected duration', 'cycle_end':'Cycle ends at',
    'next_evaluation':'Next evaluation', 'override_until':'Override expires at',
    'simulation_until':'Simulation expires at', 'last_state_change':'Last state change',
}
class ControllerSensor(ControllerEntity, SensorEntity):
    def __init__(self, entry, key):
        super().__init__(entry,key,LABELS[key])
        if key == 'temperature':
            self._attr_native_unit_of_measurement = '°C'
            self._attr_device_class = 'temperature'
        elif key == 'duration':
            self._attr_native_unit_of_measurement = 'min'
        elif key in ('cycle_end','next_evaluation','override_until','simulation_until','last_state_change'):
            self._attr_device_class = 'timestamp'

    @property
    def native_value(self):
        diagnostic = self.record.get('diagnostic')
        if self.key == 'diagnostic_status':
            return diagnostic.status if diagnostic else None
        if self.key == 'diagnostic_result':
            return (f"{diagnostic.last_command}: {diagnostic.last_result}; "
                    f"attempts={diagnostic.attempts}") if diagnostic else None
        result = self.record.get('environment')
        cycle = self.cycle
        if self.key == 'status': return cycle.state if cycle else 'evaluation_only'
        if self.key == 'temperature': return result.celsius if result else None
        if self.key == 'source': return result.source if result else None
        if self.key == 'duration': return result.duration_minutes if result else None
        if self.key == 'cycle_end': return cycle.deadline if cycle else None
        if self.key == 'next_evaluation': return self.record.get('next_evaluation')
        if self.key == 'override_until': return cycle.override_until if cycle else None
        if self.key == 'simulation_until': return self.record.get('simulation_until')
        if self.key == 'last_state_change': return cycle.last_state_change if cycle else None
        return None

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ControllerSensor(entry,key) for key in LABELS])

"""Read-only controller diagnostic sensors."""
from homeassistant.components.sensor import SensorEntity
from .entity_base import ControllerEntity

LABELS = {
    'switch_availability':'Switch availability', 'switch_unavailable_since':'Switch unavailable since',
    'diagnostic_status':'Diagnostic status', 'diagnostic_result':'Diagnostic result',
    'active_fault_type':'Active fault type', 'fault_since':'Fault since',
    'fault_last_attempt':'Last fault attempt', 'fault_attempts':'Fault attempts',
    'last_resolved_fault':'Last resolved fault', 'last_fault_resolution':'Last fault resolution',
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
        elif key in ('cycle_end','next_evaluation','override_until','simulation_until','last_state_change','fault_since','fault_last_attempt','last_fault_resolution','switch_unavailable_since'):
            self._attr_device_class = 'timestamp'

    @property
    def native_value(self):
        diagnostic = self.record.get('diagnostic')
        if self.key == 'diagnostic_status':
            return diagnostic.status if diagnostic else None
        if self.key == 'diagnostic_result':
            return (f"{diagnostic.last_command}: {diagnostic.last_result}; "
                    f"attempts={diagnostic.attempts}") if diagnostic else None
        if self.key in ('switch_availability', 'switch_unavailable_since'):
            return self.record.get(self.key)
        result = self.record.get('environment')
        cycle = self.cycle
        if self.key.startswith('fault_') or self.key in ('active_fault_type','last_resolved_fault','last_fault_resolution'):
            if cycle is None:
                return None
            fault = cycle.fault or {}
            resolved = cycle.last_resolved_fault or {}
            values = {
                'active_fault_type': fault.get('type') or 'none',
                'fault_since': fault.get('first_occurred'),
                'fault_last_attempt': fault.get('last_attempt'),
                'fault_attempts': fault.get('attempts', 0),
                'last_resolved_fault': resolved.get('type') or 'none',
                'last_fault_resolution': resolved.get('resolved_at'),
            }
            value = values.get(self.key)
            if self.key in ('fault_since','fault_last_attempt','last_fault_resolution') and value:
                from datetime import datetime
                return datetime.fromisoformat(value)
            return value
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

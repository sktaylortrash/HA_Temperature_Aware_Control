"""Observational switch availability monitoring (TAC-061)."""
from datetime import datetime, timezone
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later, async_track_state_change_event

GRACE_SECONDS = 15

class SwitchAvailabilityMonitor:
    """Observe a switch without commanding it or altering controller faults."""
    def __init__(self, hass, entity_id, record, notify):
        self.hass, self.entity_id, self.record, self.notify = hass, entity_id, record, notify
        self._cancel_timer = None
        self._unsubscribe = None
        self._closed = False
        self._generation = 0

    def _unavailable(self):
        state = self.hass.states.get(self.entity_id)
        return state is None or state.state in ('unknown', 'unavailable')

    @callback
    def start(self):
        self._unsubscribe = async_track_state_change_event(self.hass, [self.entity_id], self._changed)
        self._refresh()

    @callback
    def _changed(self, event):
        self._refresh()

    @callback
    def _refresh(self):
        if self._closed:
            return
        if not self._unavailable():
            self._generation += 1
            if self._cancel_timer:
                self._cancel_timer()
                self._cancel_timer = None
            if self.record.get('switch_availability') != 'available':
                self.record['switch_availability'] = 'available'
                self.record['switch_unavailable_since'] = None
                self.notify()
            return
        if self.record.get('switch_availability') in ('grace', 'unavailable'):
            return
        self.record['switch_availability'] = 'grace'
        self.record['switch_unavailable_since'] = datetime.now(timezone.utc)
        self.notify()
        self._generation += 1
        generation = self._generation
        self._cancel_timer = async_call_later(self.hass, GRACE_SECONDS, lambda now: self._expire(generation))

    @callback
    def _expire(self, generation):
        if self._closed or generation != self._generation:
            return
        self._cancel_timer = None
        if not self._unavailable():
            self._refresh()
            return
        self.record['switch_availability'] = 'unavailable'
        self.notify()

    @callback
    def close(self):
        self._closed = True
        self._generation += 1
        if self._cancel_timer:
            self._cancel_timer()
            self._cancel_timer = None
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None

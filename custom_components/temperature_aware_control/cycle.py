"""Timed Cycle executor. Prototype: no verification/retries/overrides yet."""
import asyncio
import logging
from datetime import datetime, timezone
from homeassistant.helpers.storage import Store
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.core import callback
from .cycle_logic import deadline_for, recovery_action, should_start

_LOGGER = logging.getLogger(__name__)

class TimedCycle:
    """One switch, one cycle, one absolute deadline."""
    def __init__(self, hass, entry_id, switch_entity):
        self.hass = hass
        self.entry_id = entry_id
        self.switch_entity = switch_entity
        self.store = Store(hass, 1, f'temperature_aware_control.{entry_id}')
        self.deadline = None
        self.state = 'idle'
        self._cancel = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def async_initialize(self):
        """Load persisted deadline and reconcile without starting a new cycle."""
        saved = await self.store.async_load() or {}
        raw = saved.get('cycle_ends_at')
        if raw:
            try:
                parsed = datetime.fromisoformat(raw)
                if parsed.tzinfo is not None:
                    self.deadline = parsed.astimezone(timezone.utc)
            except (ValueError, TypeError):
                _LOGGER.warning('Invalid saved deadline for %s', self.entry_id)
        async with self._lock:
            await self._reconcile_locked()

    async def _persist(self):
        await self.store.async_save({'cycle_ends_at': self.deadline.isoformat() if self.deadline else None})

    async def _command(self, action):
        """Issue switch command; verification is a separate milestone."""
        await self.hass.services.async_call('switch', action, {'entity_id': self.switch_entity}, blocking=True)

    def _schedule_deadline(self):
        if self._cancel:
            self._cancel()
            self._cancel = None
        if self.deadline and not self._closed:
            self._cancel = async_track_point_in_utc_time(self.hass, self._deadline_callback, self.deadline)

    @callback
    def _deadline_callback(self, now):
        self._cancel = None
        if not self._closed:
            self.hass.async_create_task(self.async_expire())

    async def _reconcile_locked(self):
        action = recovery_action(self.deadline, datetime.now(timezone.utc))
        if action == 'resume':
            # Reassert ON after restart, without extending the original deadline.
            self.state = 'starting'
            try:
                await self._command('turn_on')
            except Exception:
                self.state = 'fault'
                _LOGGER.exception('Failed to restore switch ON: %s', self.switch_entity)
                self._schedule_deadline()
                return
            self.state = 'running'
            self._schedule_deadline()
        elif action == 'expire':
            await self._stop_locked()
        else:
            self.state = 'idle'

    async def async_start(self, duration_minutes):
        async with self._lock:
            if self._closed or not should_start(duration_minutes, self.deadline is not None, True):
                return False
            self.state = 'starting'
            # Persist deadline BEFORE energizing the outlet to survive a crash.
            self.deadline = deadline_for(datetime.now(timezone.utc), duration_minutes)
            await self._persist()
            self._schedule_deadline()
            try:
                await self._command('turn_on')
            except Exception:
                self.state = 'fault'
                _LOGGER.exception('Switch activation failed: %s', self.switch_entity)
                # Best-effort off; retain deadline if shutdown fails.
                await self._stop_locked()
                return False
            self.state = 'running'
            return True

    async def _stop_locked(self):
        self.state = 'stopping'
        try:
            await self._command('turn_off')
        except Exception:
            self.state = 'fault'
            _LOGGER.exception('Switch shutdown failed: %s', self.switch_entity)
            # Retain expired deadline to retry at next startup; do not erase evidence.
            return False
        self.deadline = None
        if self._cancel:
            self._cancel()
            self._cancel = None
        await self._persist()
        self.state = 'idle'
        return True

    async def async_expire(self):
        async with self._lock:
            if self._closed or self.deadline is None:
                return
            if self.deadline > datetime.now(timezone.utc):
                self._schedule_deadline()
                return
            await self._stop_locked()

    async def async_shutdown(self):
        """Unload callbacks; do not turn off an active cycle on integration reload."""
        self._closed = True
        if self._cancel:
            self._cancel()
            self._cancel = None

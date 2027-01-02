"""Timed-cycle executor with persistent timed/indefinite overrides."""
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from homeassistant.helpers.storage import Store
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.core import callback
from .cycle_logic import deadline_for, recovery_action, should_start
from .override_logic import expiration, effective_mode, MODES
from .retry_engine import RealSwitchExecutor, run_with_retries
_LOGGER = logging.getLogger(__name__)

class TimedCycle:
    def __init__(self, hass, entry_id, switch_entity, verify_delay=5, retries=2, retry_delay=5, mobile_service=None):
        self.hass, self.entry_id, self.switch_entity = hass, entry_id, switch_entity
        self.store = Store(hass, 1, f'temperature_aware_control.{entry_id}')
        self.verify_delay = float(verify_delay)
        self.retries = int(retries)
        self.retry_delay = float(retry_delay)
        self.mobile_service = mobile_service
        if not 1 <= self.verify_delay <= 60 or not 0 <= self.retries <= 5 or not 1 <= self.retry_delay <= 60:
            raise ValueError('Invalid verification settings')
        self.deadline = None
        self.override_mode = 'automatic'
        self.override_until = None
        self._state = 'initializing'
        self.last_state_change = datetime.now(timezone.utc)
        self.on_change = None
        self.state = 'idle'
        self._cancel = None
        self._override_cancel = None
        self._recovery_cancel = None
        self.shutdown_pending = False
        self.shutdown_attempts = 0
        self.fault = None
        self.last_resolved_fault = None
        self.fault_diagnostic_marker = None
        self._lock = asyncio.Lock()
        self._closed = False
        self.diagnostic_active = False
        self._real_executor = RealSwitchExecutor(hass, switch_entity)

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, value):
        if self._state != value:
            self._state = value
            self.last_state_change = datetime.now(timezone.utc)
            self._notify()

    def _notify(self):
        if self.on_change is not None:
            self.on_change()

    def _parse_time(self, raw):
        if not raw:
            return None
        try:
            value = datetime.fromisoformat(raw)
            return value.astimezone(timezone.utc) if value.tzinfo else None
        except (TypeError, ValueError):
            return None

    async def async_initialize(self):
        saved = await self.store.async_load() or {}
        self.deadline = self._parse_time(saved.get('cycle_ends_at'))
        self.shutdown_pending = bool(saved.get('shutdown_pending', False))
        self.shutdown_attempts = int(saved.get('shutdown_attempts', 0))
        self.fault = saved.get('fault') if isinstance(saved.get('fault'), dict) and saved['fault'].get('active') else None
        self.last_resolved_fault = saved.get('last_resolved_fault')
        self.fault_diagnostic_marker = saved.get('fault_diagnostic_marker')
        if self.shutdown_pending and not self.fault:
            self._set_fault('shutdown_verification_failed', 'off', self._observed())
        elif self.fault and self.fault.get('required_state') == 'off':
            self.shutdown_pending = True
        mode = saved.get('override_mode', 'automatic')
        self.override_mode = mode if mode in MODES else 'automatic'
        self.override_until = self._parse_time(saved.get('override_until'))
        async with self._lock:
            if effective_mode(self.override_mode, self.override_until, datetime.now(timezone.utc)) == 'automatic' and self.override_mode != 'automatic':
                self.override_mode, self.override_until = 'automatic', None
                await self._persist()
            await self._reconcile_locked()
            self._schedule_override()

    async def _persist(self):
        await self.store.async_save({
            'cycle_ends_at': self.deadline.isoformat() if self.deadline else None,
            'override_mode': self.override_mode,
            'override_until': self.override_until.isoformat() if self.override_until else None,
            'shutdown_pending': self.shutdown_pending,
            'shutdown_attempts': self.shutdown_attempts,
            'fault': self.fault,
            'last_resolved_fault': self.last_resolved_fault,
            'fault_diagnostic_marker': self.fault_diagnostic_marker,
        })
        self._notify()

    def _observed(self):
        state = self.hass.states.get(self.switch_entity)
        return state.state if state else 'missing'

    def _set_fault(self, kind, required_state, observed_state):
        now = datetime.now(timezone.utc).isoformat()
        if self.fault and self.fault.get('type') == kind:
            self.fault.update(last_attempt=now, attempts=self.shutdown_attempts,
                              observed_state=observed_state)
        else:
            self.fault = dict(active=True, type=kind, first_occurred=now,
                              last_attempt=now, attempts=self.shutdown_attempts,
                              required_state=required_state, observed_state=observed_state)
        self._notify()

    def _resolve_fault(self):
        if self.fault:
            self.last_resolved_fault = dict(type=self.fault['type'],
                resolved_at=datetime.now(timezone.utc).isoformat())
            self.fault = None
            self._notify()

    async def _notify_fault(self, message):
        """Best-effort persistent and optional mobile notifications."""
        title = f'Temperature-Aware Control fault: {self.switch_entity}'
        try:
            await self.hass.services.async_call('persistent_notification','create',
                {'title':title,'message':message,'notification_id':f'tac_{self.entry_id}'}, blocking=True)
        except Exception:
            _LOGGER.exception('Persistent notification failed')
        if self.mobile_service:
            try:
                await self.hass.services.async_call('notify',self.mobile_service,
                    {'title':title,'message':message},blocking=True)
            except Exception:
                _LOGGER.exception('Mobile notification failed')

    async def _command(self, action, notify_failure=True):
        """Issue and verify switch state with bounded retries."""
        result = await run_with_retries(self._real_executor, action,
            self.retries, self.retry_delay, self.verify_delay)
        if result.success:
            return
        desired = 'on' if action == 'turn_on' else 'off'
        message = (f'Failed to set {self.switch_entity} {desired} after '
                   f'{result.attempts} attempts. {result.error}')
        _LOGGER.error(message)
        if notify_failure:
            await self._notify_fault(message)
        raise RuntimeError(message)

    def _schedule_shutdown_recovery(self):
        if self._recovery_cancel:
            self._recovery_cancel()
            self._recovery_cancel = None
        if self.shutdown_pending and not self._closed:
            # 60, 120, 240, then capped at 300 seconds.
            delay = min(300, 60 * (2 ** min(max(self.shutdown_attempts - 1, 0), 3)))
            when = datetime.now(timezone.utc) + timedelta(seconds=delay)
            self._recovery_cancel = async_track_point_in_utc_time(
                self.hass, self._recovery_callback, when)

    @callback
    def _recovery_callback(self, now):
        self._recovery_cancel = None
        if not self._closed and self.shutdown_pending:
            self.hass.async_create_task(self.async_retry_shutdown())

    async def async_retry_shutdown(self):
        async with self._lock:
            if self._closed or not self.shutdown_pending:
                return
            try:
                await self._command('turn_off', notify_failure=False)
            except Exception:
                self.shutdown_attempts += 1
                self._set_fault('shutdown_verification_failed', 'off', self._observed())
                self.state = 'fault'
                await self._persist()
                self._schedule_shutdown_recovery()
                return
            self.shutdown_pending = False
            self.shutdown_attempts = 0
            self._resolve_fault()
            self.deadline = None
            if self._cancel:
                self._cancel()
                self._cancel = None
            await self._persist()
            self.state = 'idle' if self.override_mode == 'automatic' else 'override_off'
            await self._notify_fault('Shutdown recovery succeeded: switch verified OFF.')

    def _schedule_deadline(self):
        if self._cancel:
            self._cancel()
            self._cancel = None
        if self.deadline and not self._closed and self.override_mode == 'automatic':
            self._cancel = async_track_point_in_utc_time(self.hass, self._deadline_callback, self.deadline)

    def _schedule_override(self):
        if self._override_cancel:
            self._override_cancel()
            self._override_cancel = None
        if self.override_mode != 'automatic' and self.override_until and not self._closed:
            self._override_cancel = async_track_point_in_utc_time(self.hass, self._override_callback, self.override_until)

    @callback
    def _deadline_callback(self, now):
        self._cancel = None
        if not self._closed:
            self.hass.async_create_task(self.async_expire())

    @callback
    def _override_callback(self, now):
        self._override_cancel = None
        if not self._closed:
            self.hass.async_create_task(self.async_expire_override())

    async def _reconcile_locked(self):
        if self.shutdown_pending or self.fault:
            await self._stop_locked(clear_deadline=True)
            return
        if self.override_mode == 'force_on':
            self.state = 'override_on'
            try:
                await self._command('turn_on')
            except Exception:
                self._set_fault('activation_failed', 'on', self._observed())
                await self._persist()
                self.state = 'fault'
                _LOGGER.exception('Failed to restore Force On for %s', self.switch_entity)
            return
        if self.override_mode == 'force_off':
            self.state = 'override_off'
            await self._stop_locked(clear_deadline=True)
            return
        action = recovery_action(self.deadline, datetime.now(timezone.utc))
        if action == 'resume':
            self.state = 'starting'
            try:
                await self._command('turn_on')
            except Exception:
                self._set_fault('activation_failed', 'on', self._observed())
                await self._persist()
                self.state = 'fault'
                _LOGGER.exception('Failed to resume %s', self.switch_entity)
            else:
                self.state = 'running'
            self._schedule_deadline()
        elif action == 'expire':
            await self._stop_locked(clear_deadline=True)
        else:
            # No persisted cycle must never silently imply the plug is OFF.
            observed = self.hass.states.get(self.switch_entity)
            if observed is None or observed.state != 'off':
                await self._stop_locked(clear_deadline=True)
            else:
                self.state = 'idle'

    async def async_start(self, minutes):
        async with self._lock:
            if self._closed or self.shutdown_pending or self.state == 'fault' or self.diagnostic_active or self.override_mode != 'automatic' or not should_start(minutes, self.deadline is not None, True):
                return False
            self.deadline = deadline_for(datetime.now(timezone.utc), minutes)
            self.state = 'starting'
            await self._persist()
            self._schedule_deadline()
            try:
                await self._command('turn_on')
            except Exception:
                self._set_fault('activation_failed', 'on', self._observed())
                await self._persist()
                self.state = 'fault'
                _LOGGER.exception('Switch activation failed: %s', self.switch_entity)
                await self._stop_locked(clear_deadline=True)
                return False
            self.state = 'running'
            return True

    async def _stop_locked(self, clear_deadline=True):
        self.shutdown_pending = True
        await self._persist()
        self.state = 'stopping'
        try:
            await self._command('turn_off')
        except Exception:
            self.state = 'fault'
            self.shutdown_attempts += 1
            self._set_fault('shutdown_verification_failed', 'off', self._observed())
            await self._persist()
            self._schedule_shutdown_recovery()
            _LOGGER.exception('Switch shutdown failed: %s', self.switch_entity)
            return False
        self.shutdown_pending = False
        self.shutdown_attempts = 0
        self._resolve_fault()
        if self._recovery_cancel:
            self._recovery_cancel()
            self._recovery_cancel = None
        if clear_deadline:
            self.deadline = None
        if self._cancel:
            self._cancel()
            self._cancel = None
        await self._persist()
        self.state = 'override_off' if self.override_mode == 'force_off' else 'idle'
        return True

    async def async_expire(self):
        async with self._lock:
            if self._closed or self.override_mode != 'automatic' or self.deadline is None:
                return
            if self.deadline > datetime.now(timezone.utc):
                self._schedule_deadline()
                return
            await self._stop_locked()

    async def async_set_override(self, mode, hours=None):
        if mode not in MODES:
            raise ValueError('Invalid mode')
        if mode == 'automatic' and hours is not None:
            raise ValueError('Automatic mode cannot have duration')
        until = expiration(datetime.now(timezone.utc), hours) if mode != 'automatic' else None
        async with self._lock:
            if self._closed:
                raise RuntimeError('Controller unloaded')
            if self.diagnostic_active:
                raise RuntimeError('Override changes disabled during diagnostics')
            if self.shutdown_pending or self.state == 'fault':
                raise RuntimeError('Cannot change override while shutdown fault is unresolved')
            # Save the new mode first, so a restart preserves the request.
            self.override_mode, self.override_until = mode, until
            await self._persist()
            self._schedule_override()
            if self._cancel:
                self._cancel()
                self._cancel = None
            if mode == 'force_on':
                # A forced-on period replaces the previous timed cycle.
                self.deadline = None
                await self._persist()
                self.state = 'override_on'
                try:
                    await self._command('turn_on')
                except Exception:
                    self.state = 'fault'
                    _LOGGER.exception('Force On failed: %s', self.switch_entity)
            elif mode == 'force_off':
                await self._stop_locked()
            else:
                # Return to automatic without starting a new cycle.
                await self._stop_locked()

    async def async_expire_override(self):
        async with self._lock:
            if self._closed or self.override_mode == 'automatic':
                return
            if self.override_until is None:
                return
            if self.override_until > datetime.now(timezone.utc):
                self._schedule_override()
                return
            self.override_mode, self.override_until = 'automatic', None
            await self._persist()
            # No immediate new heating cycle on expiration.
            await self._stop_locked()

    async def async_prepare_unload(self):
        """Fail closed on reload/unload without altering persisted deadlines.

        On the next setup, reconciliation resumes an unexpired cycle at its
        original deadline; expired cycles stay off.
        """
        async with self._lock:
            if self._closed:
                return True
            try:
                await self._command('turn_off')
            except Exception:
                self.state = 'fault'
                _LOGGER.exception('Unable to verify switch OFF during unload: %s', self.switch_entity)
                return False
            # Keep the absolute cycle and override deadlines in storage.
            # Prevent any callbacks from re-energizing while unloading.
            self._closed = True
            for cancel in (self._cancel, self._override_cancel, self._recovery_cancel):
                if cancel:
                    cancel()
            self._cancel = self._override_cancel = self._recovery_cancel = None
            return True

    async def async_shutdown(self):
        self._closed = True
        for cancel in (self._cancel, self._override_cancel, self._recovery_cancel):
            if cancel:
                cancel()
        self._cancel = self._override_cancel = self._recovery_cancel = None

"""Controller-local, non-persistent, dry-run switch verification diagnostics."""
import asyncio
from datetime import datetime, timedelta, timezone
from .retry_engine import SimulatedSwitchExecutor, run_with_retries
from homeassistant.helpers.storage import Store

SCENARIOS = ("on_failure", "off_failure", "both_failures", "on_retry_success", "off_retry_success", "restart_interruption", "fault_persistence")

class Diagnostic:
    def __init__(self, hass, cycle, changed):
        self.hass, self.cycle, self.changed = hass, cycle, changed
        self.status = "idle"
        self.scenario = "normal"
        self.expires_at = None
        self.attempts = 0
        self.last_command = None
        self.last_result = None
        self._task = None
        self._timeout = None
        self._closed = False
        self._reserved = False
        self._marker = Store(hass, 1, f"temperature_aware_control.diagnostic.{cycle.entry_id}")

    @property
    def active(self):
        return self._task is not None and not self._task.done()

    def _changed(self):
        self.changed()

    async def recover_marker(self):
        """Report evidence from a previous interruption; never restore a session."""
        if isinstance(getattr(self.cycle, "fault_diagnostic_marker", None), dict):
            marker = self.cycle.fault_diagnostic_marker
            original = marker.get('first_occurred')
            self.last_command = 'fault_persistence'
            self.attempts = 0
            valid = (marker.get('type') == 'diagnostic_shutdown_failure'
                     and bool(original) and marker.get('required_state') == 'off'
                     and self.cycle.fault is None and not self.cycle.shutdown_pending)
            self.status = 'passed' if valid else 'failed'
            self.last_result = 'timestamp_preserved' if valid else 'invalid_marker_or_live_fault'
            async with self.cycle._lock:
                self.cycle.fault_diagnostic_marker = None
                await self.cycle._persist()
            self._changed()
            try:
                await self.hass.services.async_call('persistent_notification', 'create',
                    {'title': '[TEST] TAC fault persistence recovery',
                     'message': f'Result: {self.status}; original fault timestamp: {original}; physical switch untouched by diagnostic.',
                     'notification_id': f'tac_fault_persistence_{self.cycle.entry_id}'}, blocking=True)
            except Exception:
                pass
            return
        saved = await self._marker.async_load() or {}
        if saved.get('scenario') != 'restart_interruption':
            return
        # Recovery is observational: never command a switch or start a cycle.
        safe = (self.cycle.state == 'idle' and self.cycle.deadline is None
                and self.cycle.override_mode == 'automatic'
                and not self.cycle.diagnostic_active)
        self.status = 'passed' if safe else 'failed'
        self.last_command = 'restart_interruption'
        self.last_result = 'recovered' if safe else 'controller_not_idle'
        self.attempts = 0
        await self._marker.async_remove()
        self._changed()
        title = f'[TEST] Temperature-Aware Control: Diagnostic Restart Recovery'
        message = (f'Restart interruption {self.status}; session restored: no; '
                   f'controller state: {self.cycle.state}; diagnostic switch commands: 0.')
        try:
            await self.hass.services.async_call('persistent_notification', 'create',
                {'title': title, 'message': message,
                 'notification_id': f'tac_restart_test_{self.cycle.entry_id}'}, blocking=True)
        except Exception:
            # Notification failure must not block controller startup.
            pass

    async def start(self, scenario):
        if scenario not in SCENARIOS:
            raise ValueError("Unknown diagnostic scenario")
        if self._closed or self._reserved or self.active:
            raise ValueError("Diagnostic already running or unloaded")
        async with self.cycle._lock:
            if (self.cycle.state != "idle" or self.cycle.deadline is not None
                    or self.cycle.override_mode != "automatic"
                    or bool(getattr(self.cycle, 'fault', None))
                    or bool(getattr(self.cycle, 'shutdown_pending', False))):
                raise ValueError("Controller must be idle with automatic override")
            physical = self.hass.states.get(self.cycle.switch_entity)
            if physical is None or physical.state != "off":
                raise ValueError("Physical switch must report off")
            if scenario == 'fault_persistence':
                self.cycle.fault_diagnostic_marker = {
                    'type': 'diagnostic_shutdown_failure',
                    'first_occurred': datetime.now(timezone.utc).isoformat(),
                    'required_state': 'off', 'observed_state': 'simulated_unavailable',
                }
                await self.cycle._persist()
            if scenario == 'restart_interruption':
                await self._marker.async_save({
                    'scenario': scenario,
                    'started_at': datetime.now(timezone.utc).isoformat(),
                    'expected_interruption': True,
                })
            self.cycle.diagnostic_active = True
            self._reserved = True
            self.scenario = scenario
            self.status = "running"
            self.attempts = 0
            self.last_command = None
            self.last_result = None
            self.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
            self._task = self.hass.async_create_task(self._run(scenario))
            self._timeout = self.hass.loop.call_later(600, self._expire)
            self._changed()

    def _expire(self):
        if self.active:
            self._task.cancel()
        self.scenario = "normal"
        self.expires_at = None
        if self.status == "running":
            self.status = "expired"
        self._changed()

    async def _verify(self, executor, command):
        self.last_command = command
        def on_attempt(count, success, observed):
            self.attempts += 1
            self.last_result = 'success' if success else 'failure'
            self._changed()
        result = await run_with_retries(executor, command, self.cycle.retries,
            self.cycle.retry_delay, 0, on_attempt)
        return result.success

    async def _run(self, scenario):
        try:
            if scenario == 'fault_persistence':
                self.status = 'waiting_for_restart'
                self._changed()
                await asyncio.sleep(120)
                self.status = 'expired'
                async with self.cycle._lock:
                    self.cycle.fault_diagnostic_marker = None
                    await self.cycle._persist()
                return
            if scenario == 'restart_interruption':
                self.status = 'waiting_for_restart'
                self._changed()
                await asyncio.sleep(120)
                self.status = 'expired'
                await self._marker.async_remove()
                return
            executor = SimulatedSwitchExecutor(scenario)
            if scenario == "on_failure":
                ok = await self._verify(executor, "turn_on")
            elif scenario == "off_failure":
                await self._verify(executor, "turn_on")
                ok = await self._verify(executor, "turn_off")
            elif scenario == "both_failures":
                first = await self._verify(executor, "turn_on")
                second = await self._verify(executor, "turn_off")
                ok = first and second
            elif scenario == "on_retry_success":
                ok = await self._verify(executor, "turn_on")
            else:
                await self._verify(executor, "turn_on")
                ok = await self._verify(executor, "turn_off")
            self.status = "passed" if ok else "failed"
            if not ok:
                title = f"[TEST] Temperature-Aware Control: {self.cycle.switch_entity}"
                message = (f"Simulated verification failure ({scenario}); "
                           f"attempts: {self.attempts}; physical switch not operated.")
                await self.hass.services.async_call("persistent_notification", "create",
                    {"title": title, "message": message,
                     "notification_id": f"tac_test_{self.cycle.entry_id}"}, blocking=True)
                if self.cycle.mobile_service:
                    await self.hass.services.async_call("notify", self.cycle.mobile_service,
                        {"title": title, "message": message}, blocking=True)
        except asyncio.CancelledError:
            self.status = "cancelled"
            raise
        except Exception:
            self.status = "error"
        finally:
            if self._timeout:
                self._timeout.cancel()
                self._timeout = None
            self.scenario = "normal"
            self.expires_at = None
            self.cycle.diagnostic_active = False
            self._reserved = False
            self._changed()

    def close(self):
        self._closed = True
        if self._timeout:
            self._timeout.cancel()
            self._timeout = None
        if self.active:
            self._task.cancel()
        self.scenario = "normal"
        self.expires_at = None

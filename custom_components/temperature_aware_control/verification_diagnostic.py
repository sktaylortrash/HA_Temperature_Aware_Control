"""Controller-local, non-persistent, dry-run switch verification diagnostics."""
import asyncio
from datetime import datetime, timedelta, timezone
from .retry_engine import SimulatedSwitchExecutor, run_with_retries

SCENARIOS = ("on_failure", "off_failure", "both_failures", "on_retry_success", "off_retry_success")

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

    @property
    def active(self):
        return self._task is not None and not self._task.done()

    def _changed(self):
        self.changed()

    async def start(self, scenario):
        if scenario not in SCENARIOS:
            raise ValueError("Unknown diagnostic scenario")
        if self._closed or self._reserved or self.active:
            raise ValueError("Diagnostic already running or unloaded")
        async with self.cycle._lock:
            if (self.cycle.state != "idle" or self.cycle.deadline is not None
                    or self.cycle.override_mode != "automatic"):
                raise ValueError("Controller must be idle with automatic override")
            physical = self.hass.states.get(self.cycle.switch_entity)
            if physical is None or physical.state != "off":
                raise ValueError("Physical switch must report off")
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

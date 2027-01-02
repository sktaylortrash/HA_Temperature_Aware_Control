"""One retry algorithm for physical and dry-run switch executors."""
import asyncio
from dataclasses import dataclass

@dataclass(frozen=True)
class RetryResult:
    success: bool
    attempts: int
    error: str | None = None

async def run_with_retries(executor, action, retries, retry_delay, verify_delay, on_attempt=None):
    """Executor returns (success, observed); cancellation propagates."""
    if action not in ("turn_on", "turn_off"):
        raise ValueError("Unsupported switch command")
    error = None
    for index in range(retries + 1):
        try:
            success, observed = await executor.attempt(action, verify_delay)
            if success:
                if on_attempt:
                    on_attempt(index + 1, True, observed)
                return RetryResult(True, index + 1)
            error = f"Expected {'on' if action == 'turn_on' else 'off'}, observed {observed}"
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        if on_attempt:
            on_attempt(index + 1, False, error)
        if index < retries:
            await asyncio.sleep(retry_delay)
    return RetryResult(False, retries + 1, error)

class RealSwitchExecutor:
    def __init__(self, hass, entity_id):
        self.hass, self.entity_id = hass, entity_id

    async def attempt(self, action, verify_delay):
        await self.hass.services.async_call("switch", action,
            {"entity_id": self.entity_id}, blocking=True)
        await asyncio.sleep(verify_delay)
        state = self.hass.states.get(self.entity_id)
        observed = state.state if state else "missing"
        return observed == ("on" if action == "turn_on" else "off"), observed

class SimulatedSwitchExecutor:
    """No Home Assistant switch calls or state writes."""
    def __init__(self, scenario):
        self.scenario = scenario
        self.counts = {"turn_on": 0, "turn_off": 0}

    async def attempt(self, action, verify_delay):
        self.counts[action] += 1
        index = self.counts[action]
        failure = (self.scenario == "both_failures"
                   or (self.scenario == "on_failure" and action == "turn_on")
                   or (self.scenario == "off_failure" and action == "turn_off")
                   or (self.scenario == "on_retry_success" and action == "turn_on" and index == 1)
                   or (self.scenario == "off_retry_success" and action == "turn_off" and index == 1))
        desired = "on" if action == "turn_on" else "off"
        return not failure, ("off" if desired == "on" else "on") if failure else desired

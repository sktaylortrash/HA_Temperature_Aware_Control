import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock

BASE = Path(__file__).resolve().parents[1] / 'custom_components' / 'temperature_aware_control'
for name in ('custom_components', 'custom_components.temperature_aware_control'):
    module = types.ModuleType(name)
    module.__path__ = [str(BASE)]
    sys.modules.setdefault(name, module)

def load(name):
    path = BASE / (name + '.py')
    spec = importlib.util.spec_from_file_location('custom_components.temperature_aware_control.' + name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod

engine = load('retry_engine')
diagnostic_module = load('verification_diagnostic')

class RetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_on_and_off(self):
        hass = Mock()
        hass.services.async_call = AsyncMock()
        hass.states.get.side_effect = [Mock(state='on'), Mock(state='off')]
        executor = engine.RealSwitchExecutor(hass, 'switch.test')
        for action in ('turn_on', 'turn_off'):
            result = await engine.run_with_retries(executor, action, 0, 0, 0)
            self.assertTrue(result.success)
        self.assertEqual(hass.services.async_call.await_count, 2)

    async def test_real_retry_and_exhaustion(self):
        hass = Mock()
        hass.services.async_call = AsyncMock()
        hass.states.get.side_effect = [Mock(state='off'), Mock(state='on'), Mock(state='off'), Mock(state='off'), Mock(state='off')]
        executor = engine.RealSwitchExecutor(hass, 'switch.test')
        result = await engine.run_with_retries(executor, 'turn_on', 2, 0, 0)
        self.assertEqual((result.success, result.attempts), (True, 2))
        result = await engine.run_with_retries(executor, 'turn_on', 2, 0, 0)
        self.assertEqual((result.success, result.attempts), (False, 3))

    async def test_simulated_scenarios_no_services(self):
        for scenario, action, expected in [
            ('on_failure', 'turn_on', (False, 3)),
            ('off_failure', 'turn_off', (False, 3)),
            ('both_failures', 'turn_on', (False, 3)),
            ('both_failures', 'turn_off', (False, 3)),
            ('on_retry_success', 'turn_on', (True, 2)),
            ('off_retry_success', 'turn_off', (True, 2)),
        ]:
            with self.subTest(scenario=scenario, action=action):
                executor = engine.SimulatedSwitchExecutor(scenario)
                result = await engine.run_with_retries(executor, action, 2, 0, 0)
                self.assertEqual((result.success, result.attempts), expected)

    async def test_service_exception_retried(self):
        hass = Mock()
        hass.services.async_call = AsyncMock(side_effect=[RuntimeError('unreachable'), None])
        hass.states.get.return_value = Mock(state='on')
        result = await engine.run_with_retries(engine.RealSwitchExecutor(hass, 'switch.test'), 'turn_on', 1, 0, 0)
        self.assertEqual((result.success, result.attempts), (True, 2))

    async def test_cancellation_propagates(self):
        executor = Mock()
        executor.attempt = AsyncMock(side_effect=asyncio.CancelledError())
        with self.assertRaises(asyncio.CancelledError):
            await engine.run_with_retries(executor, 'turn_on', 2, 0, 0)

    async def test_invalid_action_rejected(self):
        with self.assertRaises(ValueError):
            await engine.run_with_retries(engine.SimulatedSwitchExecutor('normal'), 'toggle', 0, 0, 0)

    async def test_diagnostic_guard_and_notifications(self):
        hass = Mock()
        hass.loop = asyncio.get_running_loop()
        hass.async_create_task = asyncio.create_task
        hass.services.async_call = AsyncMock()
        hass.states.get.return_value = Mock(state='off')
        cycle = Mock()
        cycle._lock = asyncio.Lock()
        cycle.state = 'idle'
        cycle.deadline = None
        cycle.override_mode = 'automatic'
        cycle.switch_entity = 'switch.test'
        cycle.retries = 2
        cycle.retry_delay = 0
        cycle.entry_id = 'test-entry'
        cycle.mobile_service = 'mobile_app_test'
        cycle.diagnostic_active = False
        d = diagnostic_module.Diagnostic(hass, cycle, Mock())
        await d.start('on_failure')
        self.assertTrue(cycle.diagnostic_active)
        with self.assertRaises(ValueError):
            await d.start('off_failure')
        await d._task
        self.assertFalse(cycle.diagnostic_active)
        self.assertEqual((d.status, d.attempts), ('failed', 3))
        self.assertEqual(hass.services.async_call.await_count, 2)
        self.assertTrue(all(call.args[0] != 'switch' for call in hass.services.async_call.await_args_list))
        self.assertIn('[TEST]', hass.services.async_call.await_args_list[0].kwargs['service_data']['title'] if 'service_data' in hass.services.async_call.await_args_list[0].kwargs else hass.services.async_call.await_args_list[0].args[2]['title'])
        d.close()

    async def test_diagnostic_rejects_on_switch_and_running(self):
        hass = Mock()
        hass.states.get.return_value = Mock(state='on')
        cycle = Mock(_lock=asyncio.Lock(), state='idle', deadline=None, override_mode='automatic')
        d = diagnostic_module.Diagnostic(hass, cycle, Mock())
        with self.assertRaises(ValueError):
            await d.start('on_failure')
        cycle.state = 'running'
        with self.assertRaises(ValueError):
            await d.start('on_failure')

    async def test_diagnostic_cancel_releases_guard(self):
        hass = Mock()
        hass.loop = asyncio.get_running_loop()
        hass.async_create_task = asyncio.create_task
        hass.states.get.return_value = Mock(state='off')
        cycle = Mock(_lock=asyncio.Lock(), state='idle', deadline=None,
                     override_mode='automatic', retries=3, retry_delay=30,
                     switch_entity='switch.test', diagnostic_active=False)
        d = diagnostic_module.Diagnostic(hass, cycle, Mock())
        await d.start('on_failure')
        await asyncio.sleep(0)
        d.close()
        try:
            await d._task
        except asyncio.CancelledError:
            pass
        self.assertFalse(cycle.diagnostic_active)

if __name__ == '__main__':
    unittest.main()

import asyncio
import unittest
from unittest.mock import Mock, AsyncMock
from test_retry_engine import diagnostic_module

class FaultPersistenceRuntime(unittest.IsolatedAsyncioTestCase):
 async def test_marker_survives_session_and_is_cleared_after_recovery(self):
  hass=Mock();hass.loop=asyncio.get_running_loop();hass.async_create_task=asyncio.create_task
  hass.services.async_call=AsyncMock();hass.states.get.return_value=Mock(state='off')
  cycle=Mock(_lock=asyncio.Lock(), state='idle', deadline=None,
    override_mode='automatic', fault=None, shutdown_pending=False,
    switch_entity='switch.test', entry_id='test-fault-marker',
    diagnostic_active=False, fault_diagnostic_marker=None)
  stored={}
  async def persist(): stored['marker']=cycle.fault_diagnostic_marker
  cycle._persist=AsyncMock(side_effect=persist)
  diag=diagnostic_module.Diagnostic(hass,cycle,Mock())
  await diag.start('fault_persistence')
  await asyncio.sleep(0)
  self.assertEqual(diag.status,'waiting_for_restart')
  original=stored['marker']['first_occurred']
  diag.close()
  try: await diag._task
  except asyncio.CancelledError: pass
  cycle.fault_diagnostic_marker=stored['marker']
  recovered=diagnostic_module.Diagnostic(hass,cycle,Mock())
  await recovered.recover_marker()
  self.assertEqual(recovered.status,'passed')
  self.assertEqual(recovered.last_result,'timestamp_preserved')
  self.assertIsNone(stored['marker'])
  self.assertIn(original,hass.services.async_call.await_args.args[2]['message'])
  self.assertNotEqual(hass.services.async_call.await_args.args[0],'switch')
if __name__=='__main__':unittest.main()

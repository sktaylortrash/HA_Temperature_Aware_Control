"""Pure timed-cycle tests; no Home Assistant dependencies."""
import importlib.util
from pathlib import Path
import sys
import unittest
from datetime import datetime, timedelta, timezone
spec = importlib.util.spec_from_file_location('tac_cycle_logic', Path(__file__).resolve().parents[1] / 'custom_components/temperature_aware_control/cycle_logic.py')
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

class CycleLogicTests(unittest.TestCase):
    def test_deadline(self):
        start=datetime(2027,1,1,8,tzinfo=timezone.utc)
        self.assertEqual(module.deadline_for(start,40),start+timedelta(minutes=40))
    def test_recovery(self):
        now=datetime(2027,1,1,8,tzinfo=timezone.utc)
        self.assertEqual(module.recovery_action(now+timedelta(minutes=2),now),'resume')
        self.assertEqual(module.recovery_action(now,now),'expire')
        self.assertEqual(module.recovery_action(None,now),'idle')
    def test_overlap_and_zero(self):
        self.assertFalse(module.should_start(20,True,True))
        self.assertFalse(module.should_start(0,False,True))
        self.assertFalse(module.should_start(None,False,True))
        self.assertTrue(module.should_start(20,False,True))
    def test_invalid_deadline(self):
        with self.assertRaises(ValueError): module.deadline_for(datetime.now(),20)

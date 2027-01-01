"""Standalone scheduling tests (no Home Assistant installation needed)."""
import importlib.util
from pathlib import Path
import sys
import unittest
from datetime import datetime, timezone, timedelta
spec = importlib.util.spec_from_file_location('tac_scheduling', Path(__file__).resolve().parents[1] / 'custom_components/temperature_aware_control/scheduling.py')
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

class ScheduleTests(unittest.TestCase):
    def test_hourly_boundary(self):
        now = datetime(2027,1,1,10,13,20,tzinfo=timezone.utc)
        self.assertEqual(module.next_aligned(now,60), datetime(2027,1,1,11,tzinfo=timezone.utc))
    def test_exact_boundary_is_future(self):
        now = datetime(2027,1,1,10,tzinfo=timezone.utc)
        self.assertEqual(module.next_aligned(now,60), datetime(2027,1,1,11,tzinfo=timezone.utc))
    def test_midnight_rollover(self):
        now = datetime(2027,1,1,23,59,tzinfo=timezone.utc)
        self.assertEqual(module.next_aligned(now,15), datetime(2027,1,2,tzinfo=timezone.utc))
    def test_relative(self):
        now = datetime(2027,1,1,10,13,tzinfo=timezone.utc)
        self.assertEqual(module.next_relative(now,45),now+timedelta(minutes=45))
    def test_invalid(self):
        with self.assertRaises(ValueError): module.next_aligned(datetime.now(timezone.utc),7)
        with self.assertRaises(ValueError): module.next_relative(datetime.now(),60)

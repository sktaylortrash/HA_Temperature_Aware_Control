import importlib.util
from pathlib import Path
import sys
import unittest
from datetime import datetime, timezone, timedelta
spec=importlib.util.spec_from_file_location('tac_simulation',Path(__file__).resolve().parents[1]/'custom_components/temperature_aware_control/simulation.py')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
class SimulationTests(unittest.TestCase):
    def test_mask(self):
        self.assertFalse(module.masked('normal','primary'))
        self.assertTrue(module.masked('primary_failed','primary'))
        self.assertFalse(module.masked('primary_failed','backup'))
        self.assertTrue(module.masked('both_failed','backup'))
    def test_expiration(self):
        now=datetime(2027,1,1,tzinfo=timezone.utc)
        self.assertEqual(module.expires_at(now),now+timedelta(minutes=10))
    def test_invalid(self):
        with self.assertRaises(ValueError):module.masked('wrong','primary')

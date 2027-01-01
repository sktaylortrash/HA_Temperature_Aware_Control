"""Signal uniqueness tests."""
import importlib.util
from pathlib import Path
import unittest
spec = importlib.util.spec_from_file_location('tac_signals',Path(__file__).resolve().parents[1]/'custom_components/temperature_aware_control/signals.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
class SignalTests(unittest.TestCase):
    def test_unique_per_entry(self):
        self.assertNotEqual(module.controller_signal('a'),module.controller_signal('b'))
    def test_stable(self):
        self.assertEqual(module.controller_signal('a'),module.controller_signal('a'))

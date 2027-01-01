import importlib.util
from pathlib import Path
import sys
import unittest
spec=importlib.util.spec_from_file_location('tac_verification',Path(__file__).resolve().parents[1]/'custom_components/temperature_aware_control/verification.py')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
class VerificationTests(unittest.TestCase):
    def test_matching(self):
        self.assertTrue(module.matches('on','on'))
        self.assertFalse(module.matches('unavailable','off'))
        self.assertFalse(module.matches(None,'on'))
    def test_attempts(self):
        self.assertEqual(module.attempt_count(2),3)
        with self.assertRaises(ValueError):module.attempt_count(6)

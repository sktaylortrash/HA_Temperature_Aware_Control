import importlib.util
from pathlib import Path
import sys
import unittest
from datetime import datetime, timedelta, timezone
spec=importlib.util.spec_from_file_location('tac_override_logic',Path(__file__).resolve().parents[1]/'custom_components/temperature_aware_control/override_logic.py')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
class OverrideTests(unittest.TestCase):
    def test_expiration(self):
        now=datetime(2027,1,1,tzinfo=timezone.utc)
        self.assertEqual(module.expiration(now,0.5),now+timedelta(minutes=30))
        self.assertIsNone(module.expiration(now,None))
    def test_expired(self):
        now=datetime(2027,1,1,tzinfo=timezone.utc)
        self.assertEqual(module.effective_mode('force_off',now,now),'automatic')
        self.assertEqual(module.effective_mode('force_on',None,now),'force_on')
    def test_invalid(self):
        with self.assertRaises(ValueError):module.expiration(datetime.now(timezone.utc),200)
        with self.assertRaises(ValueError):module.effective_mode('invalid',None,datetime.now(timezone.utc))

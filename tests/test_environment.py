"""Run with: python -m unittest discover -s tests -v"""
import unittest
import importlib.util
from pathlib import Path
import sys
spec = importlib.util.spec_from_file_location('tac_environment', Path(__file__).resolve().parents[1] / 'custom_components/temperature_aware_control/environment.py')
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
evaluate, to_celsius, validate_bands = module.evaluate, module.to_celsius, module.validate_bands

BANDS = [{'below':-20,'duration_minutes':40},{'below':-10,'duration_minutes':20},{'otherwise':True,'duration_minutes':0}]

class EnvironmentTests(unittest.TestCase):
    def test_units(self):
        self.assertAlmostEqual(to_celsius('32','°F'),0)
        self.assertEqual(to_celsius('-20','°C'),-20)
        self.assertIsNone(to_celsius('unavailable','°C'))
        self.assertIsNone(to_celsius('nan','°C'))
        self.assertIsNone(to_celsius('5',None))
    def test_boundaries(self):
        self.assertEqual(evaluate((-20,'°C'),None,0,BANDS).duration_minutes,20)
        self.assertEqual(evaluate((-10,'°C'),None,0,BANDS).duration_minutes,0)
        self.assertEqual(evaluate((-21,'°C'),None,0,BANDS).duration_minutes,40)
    def test_backup_and_recovery(self):
        self.assertEqual(evaluate(('unavailable','°C'),('-16','°C'),-2,BANDS).source,'backup')
        self.assertEqual(evaluate(('-15','°C'),('-30','°C'),-2,BANDS).source,'primary')
        self.assertIsNone(evaluate(('unknown','°C'),None,0,BANDS).duration_minutes)
    def test_validation(self):
        validate_bands(BANDS)
        for bad in ([{'otherwise':True,'duration_minutes':-1}],
                    [{'below':-10,'duration_minutes':5},{'below':-20,'duration_minutes':10},{'otherwise':True,'duration_minutes':0}],
                    [{'below':-10,'duration_minutes':5}]):
            with self.assertRaises(ValueError): validate_bands(bad)

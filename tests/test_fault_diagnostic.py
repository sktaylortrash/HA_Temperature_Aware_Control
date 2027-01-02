import ast
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'temperature_aware_control'
class FaultDiagnosticContracts(unittest.TestCase):
 def test_marker_in_same_controller_store(self):
  s=(ROOT/'cycle.py').read_text()
  for x in ("saved.get('fault_diagnostic_marker')", "'fault_diagnostic_marker': self.fault_diagnostic_marker"):
   self.assertIn(x,s)
 def test_no_real_fault_mutation(self):
  s=(ROOT/'verification_diagnostic.py').read_text()
  self.assertIn("'type': 'diagnostic_shutdown_failure'",s)
  self.assertIn("self.cycle.fault_diagnostic_marker = None",s)
  self.assertIn("await self.cycle._persist()",s)
  self.assertIn("self.cycle.fault is None",s)
  self.assertIn("'fault_persistence'",s)
if __name__=='__main__': unittest.main()

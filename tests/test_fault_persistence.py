import ast
import unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'custom_components'/'temperature_aware_control'
class FaultPersistenceContracts(unittest.TestCase):
 def test_persistence_and_migration(self):
  s=(P/'cycle.py').read_text()
  for term in ("saved.get('fault')", "saved.get('last_resolved_fault')", "'fault': self.fault", "'last_resolved_fault': self.last_resolved_fault", "if self.shutdown_pending and not self.fault"):
   self.assertIn(term,s)
 def test_fault_resolution_and_restart(self):
  s=(P/'cycle.py').read_text()
  for term in ('def _set_fault(', 'def _resolve_fault(', 'if self.shutdown_pending or self.fault:', "self._set_fault('shutdown_verification_failed'", 'self._resolve_fault()'):
   self.assertIn(term,s)
 def test_new_sensors(self):
  s=(P/'sensor.py').read_text()
  for term in ('active_fault_type','fault_since','fault_last_attempt','fault_attempts','last_resolved_fault','last_fault_resolution'):
   self.assertIn(term,s)
if __name__=='__main__':unittest.main()

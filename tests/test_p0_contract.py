"""Static contract checks for safety-critical integration hooks."""
import ast
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / 'custom_components' / 'temperature_aware_control'
class P0Contracts(unittest.TestCase):
    def test_persistent_shutdown_fields(self):
        source = (ROOT/'cycle.py').read_text()
        for field in ('shutdown_pending', 'shutdown_attempts'):
            self.assertIn("saved.get('"+field+"'", source)
            self.assertIn("'"+field+"': self."+field, source)
    def test_recovery_and_startup_hooks(self):
        tree = ast.parse((ROOT/'cycle.py').read_text())
        methods = {node.name for node in ast.walk(tree) if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef))}
        for name in ('_schedule_shutdown_recovery','async_retry_shutdown','_reconcile_locked','async_prepare_unload'):
            self.assertIn(name, methods)
    def test_shutdown_blocks_new_cycles(self):
        source=(ROOT/'cycle.py').read_text()
        self.assertIn('self.shutdown_pending or self.state ==',source)
if __name__=='__main__': unittest.main()

import ast
import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'custom_components'/'temperature_aware_control'
class SwitchOptionsTests(unittest.TestCase):
    def test_options_flow_contains_equipment_step(self):
        source=(ROOT/'config_flow.py').read_text()
        tree=ast.parse(source)
        flow=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='TemperatureAwareControlOptionsFlow')
        names={n.name for n in flow.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        self.assertIn('async_step_equipment',names)
        self.assertIn('_equipment_schema',names)
        for guard in ('cycle.deadline is not None','cycle.shutdown_pending','cycle.diagnostic_active',"new_state.state != 'off'", "old_state.state != 'off'", "'switch_in_use'"):
            self.assertIn(guard,source)
    def test_duplicate_switch_validation_uses_options(self):
        source=(ROOT/'__init__.py').read_text()
        self.assertIn('{**other.data, **other.options}',source)
    def test_translations(self):
        for name in ('strings.json','translations/en.json'):
            data=json.loads((ROOT/name).read_text())
            self.assertIn('equipment',data['options']['step'])
            self.assertIn('switch_must_be_off',data['options']['error'])
if __name__=='__main__': unittest.main()

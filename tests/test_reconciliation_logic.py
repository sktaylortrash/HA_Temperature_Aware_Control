"""Pure policy regression cases; no Home Assistant runtime needed."""
import sys
import unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'custom_components' / 'temperature_aware_control'))
from reconciliation_logic import RecoveryContext, decide_reconciliation

class ReconciliationPolicyTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.base = RecoveryContext(self.now, self.now + timedelta(minutes=5), 'off')

    def check(self, expected, **changes):
        self.assertEqual(decide_reconciliation(replace(self.base, **changes)), expected)

    def test_failed_activation_before_deadline(self):
        self.check('abandon_activation', activation_failed=True)
    def test_failed_activation_after_deadline(self):
        self.check('abandon_activation', activation_failed=True, deadline=self.now-timedelta(minutes=1))
    def test_failed_activation_unexpected_on(self):
        self.check('verify_off', activation_failed=True, observed='on')
    def test_verified_cycle_on(self):
        self.check('continue_cycle', activation_verified=True, observed='on')
    def test_verified_cycle_off(self):
        self.check('resume_verified_cycle', activation_verified=True)
    def test_expired_cycle_on(self):
        self.check('verify_off', activation_verified=True, deadline=self.now, observed='on')
    def test_expired_cycle_off(self):
        self.check('remain_off', activation_verified=True, deadline=self.now)
    def test_shutdown_pending_on(self):
        self.check('verify_off', shutdown_pending=True, observed='on')
    def test_shutdown_pending_off(self):
        self.check('verify_off', shutdown_pending=True)
    def test_shutdown_pending_unknown(self):
        self.check('wait_for_availability', shutdown_pending=True, observed='unknown')
    def test_force_off(self):
        self.check('verify_off', override_mode='force_off', observed='on')
    def test_force_on(self):
        self.check('apply_force_on', override_mode='force_on')
    def test_unavailable(self):
        self.check('wait_for_availability', observed='unavailable')
    def test_unverified_deadline_off(self):
        self.check('no_action')
    def test_unverified_deadline_on(self):
        self.check('verify_off', observed='on')
    def test_no_deadline_on(self):
        self.check('verify_off', deadline=None, observed='on')
    def test_original_deadline_not_mutated(self):
        original = self.base.deadline
        decide_reconciliation(replace(self.base, activation_verified=True))
        self.assertEqual(self.base.deadline, original)

if __name__ == '__main__':
    unittest.main()

"""TAC-062A: pure, side-effect-free recovery decision policy.

This module does not command hardware. Stage B will connect its decisions to
serialized, verified controller operations.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Action = Literal['verify_off', 'continue_cycle', 'resume_verified_cycle',
                 'abandon_activation', 'wait_for_availability', 'remain_off',
                 'apply_force_on', 'no_action']

@dataclass(frozen=True)
class RecoveryContext:
    now: datetime
    deadline: datetime | None
    observed: str  # on, off, unavailable, unknown, or missing
    shutdown_pending: bool = False
    activation_failed: bool = False
    activation_verified: bool = False
    override_mode: str = 'automatic'


def decide_reconciliation(ctx: RecoveryContext) -> Action:
    """Return a policy decision, never a physical command or a new deadline.

    Shutdown obligations remain authoritative even when state is unavailable.
    A deadline alone is not proof that initial activation succeeded.
    """
    if ctx.shutdown_pending:
        return 'verify_off' if ctx.observed in ('on', 'off') else 'wait_for_availability'
    if ctx.observed not in ('on', 'off'):
        return 'wait_for_availability'
    if ctx.override_mode == 'force_off':
        return 'verify_off' if ctx.observed == 'on' else 'remain_off'
    if ctx.activation_failed:
        return 'verify_off' if ctx.observed == 'on' else 'abandon_activation'
    if ctx.override_mode == 'force_on':
        return 'apply_force_on'
    if ctx.deadline is not None and ctx.deadline <= ctx.now:
        return 'verify_off' if ctx.observed == 'on' else 'remain_off'
    if ctx.deadline is not None and ctx.activation_verified:
        return 'continue_cycle' if ctx.observed == 'on' else 'resume_verified_cycle'
    # Unverified deadline must not authorize activation.
    return 'verify_off' if ctx.observed == 'on' else 'no_action'

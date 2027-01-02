# TAC-062 Stage A: Recovery decision logic

This is an additive overlay based on the TAC-061 package. Merge into the existing repository; do not remove other files.

`reconciliation_logic.py` contains a **pure policy function**, `decide_reconciliation(RecoveryContext)`, and a typed context. It does not issue switch commands, schedule work, change persisted state, or subscribe to events. The live controller **does not call this function yet**. That wiring is intentionally reserved for Stage B after policy review and tests.

Priority: outstanding shutdown > unavailable state > Force Off > failed initial activation > Force On > expired deadline > previously verified active cycle > safe idle.

The `activation_verified` flag is an explicit policy input; it is not inferred from a deadline. Stage B must establish and persist this fact correctly before allowing reconnection-based resumption.

Run `python -m unittest discover -s tests -q` from outside any directory with `select.py` shadowing Python's standard library. Existing tests plus new pure-policy tests should pass.

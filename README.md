# Temperature-Aware Control

Experimental Home Assistant integration with environmental evaluation, timed cycles, persistent overrides, switch verification/retries and controller entities.

**Use only a disconnected spare test plug.** Runtime Home Assistant integration tests are still pending; do not connect a block heater or critical equipment.

## Controller-level sensor failure simulation

 Evaluation-only controllers now expose **Sensor failure simulation** (select) and **Simulation expires at** (timestamp sensor). Options: `normal`, `primary_failed`, `backup_failed`, `both_failed`. Choosing a failure mode masks the selected sensor **only inside that controller**. Actual Home Assistant sensor states, other controllers and other automations are not modified.

 Simulations automatically reset to normal after 10 minutes, when manually cancelled, or when Home Assistant restarts / the integration reloads. Simulation is deliberately **unavailable on switch-controlling controllers**. A simulated failure can make effective temperature and selected duration unavailable. Use `normal` to end the test immediately.

 ## New controller entities
Each configured controller creates:
- Status
- Effective temperature (°C internally; Home Assistant may display its preferred unit)
- Temperature source (primary/backup)
- Selected duration (minutes)
- Cycle ends at
- Next evaluation
- Override expires at
- Fault binary sensor
- Override mode select (automatic/force_on/force_off)
- Override duration number (hours, 0.5 to 168)

Override controls: Set **Override duration** first, then select **Force On** or **Force Off**. Select **Automatic** to cancel. For indefinite overrides, use the `temperature_aware_control.set_override` action without `hours` in **Tools > Actions**. The duration number is a UI convenience and resets to one hour when the integration reloads; the actual active override expiration is persisted.

## Editing an existing controller

 Open **Settings > Devices & services > Temperature-Aware Control > Configure** on the controller entry. The options flow edits primary/backup sensors, backup adjustment, duration bands, scheduling, and verification/notification settings. Saving triggers a controller reload. It does not delete the entry or change entity unique IDs. Removing a backup sensor is supported by clearing the field. The controlled switch and execution-enable setting are deliberately not editable yet: changing equipment ownership during an active cycle needs a separate safe migration policy.

 **Safety:** A configuration reload during a running cycle preserves the absolute deadline, and restart reconciliation may reissue a switch ON command. Avoid changing settings while a test cycle is active. Do not connect a real block heater yet.

 ## Features retained
- Primary/backup sensor selection and adjustment
- Temperature-duration bands and scheduled evaluations
- Optional switch execution (off by default for new controllers)
- Absolute cycle deadlines and restart reconciliation
- Timed and indefinite persistent overrides
- Switch-state verification with bounded retries
- Persistent and optional mobile notifications on failure

## Important limitations
- Entities now subscribe to per-controller dispatcher updates rather than five-second polling. Status transitions are published when they occur; very brief transitions may still be consolidated by Home Assistant History.
- Controller entities are not yet grouped under a registered Home Assistant device.
- Existing controllers can now edit sensors, bands, scheduling and reliability settings through Configure. Switch assignment and execution enablement remain fixed for safety during early testing.
- Fault status is currently a runtime indication; faults are not independently persisted.
- Home Assistant runtime integration tests have not yet been executed.
- A switch state of `off` is not electrical-current verification. A failed shutdown can leave equipment energized.

## Tests
`python -m unittest discover -s tests -v`

GitHub Actions validates syntax, JSON and pure logic. The next milestone is full runtime integration and failure-recovery testing.

## License
MIT

## Event-driven entities

The integration now publishes per-controller dispatcher signals when temperature results, scheduling deadlines, simulation state, or Timed Cycle state/persistence changes. Entity listeners unsubscribe automatically when removed. The new **Last state change** sensor records the most recent operating-state transition for switch-controlling controllers. No five-second polling remains. This change has passed syntax and pure unit tests but needs Home Assistant runtime validation, especially for startup, reload, and override transitions.

## Thread-safety hotfix

The event-driven dispatcher callback in `entity_base.py` and its publisher callback in `__init__.py` are explicitly marked with Home Assistant's `@callback` decorator. This ensures `async_write_ha_state()` and `async_dispatcher_send()` run on the event-loop thread instead of being dispatched to an executor. No configuration entries or persistent cycle data are intentionally modified. This fix requires Home Assistant runtime validation.

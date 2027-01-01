# Temperature-Aware Control

Experimental Home Assistant integration with environmental evaluation, timed cycles, persistent overrides, switch verification/retries and controller entities.

**Use only a disconnected spare test plug.** Runtime Home Assistant integration tests are still pending; do not connect a block heater or critical equipment.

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

## Features retained
- Primary/backup sensor selection and adjustment
- Temperature-duration bands and scheduled evaluations
- Optional switch execution (off by default for new controllers)
- Absolute cycle deadlines and restart reconciliation
- Timed and indefinite persistent overrides
- Switch-state verification with bounded retries
- Persistent and optional mobile notifications on failure

## Important limitations
- Entities currently refresh every five seconds. A later milestone will use event-driven dispatcher updates.
- Controller entities are not yet grouped under a registered Home Assistant device.
- Configuration options for existing controllers are not yet editable through a UI.
- Fault status is currently a runtime indication; faults are not independently persisted.
- Home Assistant runtime integration tests have not yet been executed.
- A switch state of `off` is not electrical-current verification. A failed shutdown can leave equipment energized.

## Tests
`python -m unittest discover -s tests -v`

GitHub Actions validates syntax, JSON and pure logic. The next milestone is full runtime integration and failure-recovery testing.

## License
MIT

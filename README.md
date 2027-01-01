# Temperature-Aware Control

Experimental Home Assistant integration with environmental evaluation, scheduling, timed-cycle execution, and persistent overrides.

**Do not connect a block heater or critical equipment.** Switch verification, retries, mobile alerts, UI entities and full Home Assistant runtime tests are still missing. Use only a disconnected test plug.

## Included
- Primary/backup sensor selection, offset and Celsius/Fahrenheit normalization
- Temperature-duration bands and scheduled evaluations
- Optional switch execution (off by default for new entries)
- Absolute cycle deadline storage and restart reconciliation
- Persistent Force On, Force Off and Automatic modes with optional timed expiration
- Override expiration uses an absolute timestamp and does not start an unscheduled cycle

## Override action
In **Tools > Actions**, call `temperature_aware_control.set_override` with a controller **config entry ID** (not its entity ID). Example:

```yaml
action: temperature_aware_control.set_override
data:
  entry_id: YOUR_CONFIG_ENTRY_ID
  mode: force_off
  hours: 0.5
```

Modes: `automatic`, `force_on`, `force_off`. Omit `hours` for indefinite Force On/Off. To cancel, use `mode: automatic` without `hours`.

This is a temporary developer-facing interface; later milestones will expose select/number entities and a more convenient controller selector.

## Safety and limitations
- A successful switch service call is not proof of actual outlet state.
- Shutdown failures are logged but **not** retried or notified yet.
- Overrides and cycle deadlines persist, but hardware may be out of sync after a crash.
- Existing evaluation-only controllers remain unchanged. There is no options flow yet for adding a switch to an existing controller.
- Forced On replaces the current timed cycle. Returning to Automatic turns the switch off and waits for the next scheduled evaluation.
- Home Assistant runtime testing is pending.

## Tests
`python -m unittest discover -s tests -v`

## Next
Switch-state verification and retries, fault notifications, entities and integration tests, complete options UI and HACS distribution.

## License
MIT

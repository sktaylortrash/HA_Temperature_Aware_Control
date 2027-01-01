# Temperature-Aware Control

Experimental Home Assistant integration with temperature evaluation, scheduling, timed cycles, persistent overrides, and **switch verification with bounded retries**.

**Do not use for a connected block heater or critical equipment yet.** Runtime Home Assistant tests, entity controls, and full failure/recovery testing are still pending. Use a disconnected test plug.

## Included
- Primary/backup sensor selection, adjustment, Celsius/Fahrenheit normalization
- Temperature-duration bands and scheduled evaluations
- Optional switch execution, disabled by default on new entries
- Absolute cycle deadlines and restart reconciliation
- Persistent timed/indefinite Force On and Force Off overrides
- Verification after every switch command, with configurable delay and retries
- Persistent notification on failed switch commands; optional mobile notification

## Verification configuration
- Verification delay: 1–60 seconds, default 5
- Additional retries: 0–5, default 2 (three total attempts by default)
- Delay between retries: 1–60 seconds, default 5
- Mobile notification service: optional name after `notify.`, for example `mobile_app_phone`

An ON or OFF command succeeds only when the reported entity state matches the request. If attempts are exhausted, a fault is logged and a persistent notification is generated. A failed shutdown retains its deadline for later reconciliation. This is not a hardware guarantee and does not replace independent electrical safety controls.

## Override action
In **Tools > Actions**:
```yaml
action: temperature_aware_control.set_override
data:
  entry_id: YOUR_CONFIG_ENTRY_ID
  mode: force_off
  hours: 0.5
```
Modes: `automatic`, `force_on`, `force_off`. Omit `hours` for indefinite overrides. Returning to automatic stops the outlet and waits for the next scheduled cycle.

## Limitations
- No controller status/override entities yet; entry ID is needed for the action.
- No configuration options flow for existing controllers.
- Device verification is based on Home Assistant's reported switch state, not measured electrical current.
- Notification and service call behaviour has not been tested in a running Home Assistant instance.
- An outlet that fails to turn off can remain energized despite retries and notifications.

## Tests
`python -m unittest discover -s tests -v`

GitHub Actions runs pure-Python tests and syntax/JSON checks, not end-to-end Home Assistant tests.

## Next
Home Assistant entities and runtime integration tests, complete options UI, HACS distribution.

## License
MIT

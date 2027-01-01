# Temperature-Aware Control

Experimental Home Assistant custom integration: environmental engine, scheduler, and initial Timed Cycle execution.

**WARNING: Experimental device control. Do not connect a block heater or other critical equipment yet.** Switch verification, retries, overrides, notifications and Home Assistant runtime integration tests are not implemented. Use only a disconnected spare test plug.

## What's new
- Optional switch selector and explicit **Enable actual switch commands** toggle (off by default).
- Scheduled evaluations may start a cycle when the selected temperature band has a nonzero duration.
- Sensor changes update the decision but do not start new cycles.
- Overlapping cycles are rejected; an active cycle retains its original deadline.
- Per-controller absolute cycle deadline saved in Home Assistant storage before energizing a switch.
- After restart, an unexpired deadline resumes without resetting duration; an expired deadline triggers an off command.
- A switch command exception is logged and a failed shutdown retains the deadline for later reconciliation.
- Previous controllers without a switch remain evaluation-only.

## Known limitations
- Switch state is **not verified**. A successful service call is not proof that a plug actually switched.
- No retry or alert is sent after failure; a failed shutdown needs manual intervention.
- A sudden Home Assistant crash, unavailable switch, or power outage can leave hardware in an unexpected state.
- On integration unload/reload, an existing running cycle is not interrupted. Its absolute deadline is retained for restart recovery.
- Only one controller should own a given switch; loaded-controller collision detection is preliminary.
- Existing controllers cannot yet enable execution through an options flow. Create a new experimental controller to test.
- The temperature bands use Celsius thresholds, even if the installation displays Fahrenheit.
- No user-facing entities are registered yet. Current decision and cycle state are internal.

## Testing
Run `python -m unittest discover -s tests -v` from repository root. GitHub Actions validates syntax and pure logic. Runtime switch-control tests still need to be built.

## Development installation
Copy `custom_components/temperature_aware_control` to your Home Assistant configuration directory, restart Home Assistant, and add the integration under Settings > Devices & services. New entries ask for identity, sensors, JSON duration bands, scheduling, and optional switch control. The default schedule is hourly with a 30-second startup evaluation delay.

## Planned next
Persistent overrides, switch verification/retries, notifications, full entities and integration tests, configuration options, and HACS distribution.

## License
MIT

# Temperature-Aware Control

Experimental Home Assistant custom integration, development milestone 2: environmental evaluation.

**Not ready to control equipment.** No switch control, scheduling, runtime entities, persistence of cycle deadlines, or overrides yet.

## Installation for development

Copy `custom_components/temperature_aware_control` to your Home Assistant configuration directory, restart Home Assistant, then add **Temperature-Aware Control** in Settings > Devices & services. Existing controllers from the foundation milestone continue to load with default temperature bands.

The setup flow asks for a controller name, primary temperature sensor, optional backup sensor and backup offset, then a JSON list of temperature bands. This JSON editor is temporary until the full configuration wizard is built. Thresholds and backup adjustment are entered in Celsius, irrespective of the UI temperature preference. Sensor readings in Fahrenheit are converted automatically.

Example bands (strictly below each threshold, ascending order):

```json
[
  {"below": -20, "duration_minutes": 40},
  {"below": -10, "duration_minutes": 20},
  {"otherwise": true, "duration_minutes": 0}
]
```

At exactly -20°C, the second band applies. A valid primary sensor always takes precedence. If unavailable, the adjusted backup is used. If neither is valid, the decision is unknown, not zero minutes. The current result is internal to the integration and logged at DEBUG level; entities come later.

## Testing

Run `python -m unittest discover -s tests -v` from the repository root. GitHub Actions also runs these tests and validates Python syntax and JSON. Home Assistant integration-runtime tests have **not** yet been run.

## Next milestones

Scheduling, cycle execution, persistent overrides, device verification, entities, complete UI, and HACS distribution.

## License

MIT

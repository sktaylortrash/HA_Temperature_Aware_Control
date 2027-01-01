# Temperature-Aware Control

Experimental Home Assistant custom integration: environmental engine plus scheduling.

**Development only. This integration does not control switches or other equipment.**

## Current capabilities
- Multiple independent configuration entries
- Primary temperature sensor with optional adjusted backup
- Celsius/Fahrenheit conversion (internal temperatures and band thresholds in Celsius)
- Ordered temperature-duration bands
- Event-driven reevaluation when selected sensors change
- Scheduled reevaluation, clock-aligned or relative to startup
- Configurable delayed startup evaluation
- Missed ticks are skipped, not replayed; scheduled evaluations do not start cycles

## Development setup
Copy `custom_components/temperature_aware_control` to your Home Assistant configuration directory, restart Home Assistant, and add the integration under Settings > Devices & services. New entries ask for a controller name, sensors, JSON temperature bands, and schedule. Existing entries default to a 60-minute aligned interval and 30-second startup delay. These defaults apply only to new scheduling fields; existing entries are not overwritten.

**Note:** For aligned intervals, the number of minutes must evenly divide 1440. For example, 15, 30, 60, 90, and 120 are valid. Relative intervals can be any whole number from 1 to 1440. Startup delay can be 0 to 600 seconds. A sensor change also evaluates immediately, independent of the schedule. The initial clock-aligned schedule uses UTC boundaries; hourly boundaries are the same in every timezone, but sub-hour intervals that divide an hour also align as expected. Do not rely on this scheduler for local-day-specific operations.

Band JSON example:
```json
[
  {"below": -20, "duration_minutes": 40},
  {"below": -10, "duration_minutes": 20},
  {"otherwise": true, "duration_minutes": 0}
]
```
Exactly -20°C matches the second band. When no valid sensor exists, the result is unknown, not a zero-minute cycle. Results are currently held internally and logged at DEBUG level. Entities are planned later.

## Tests
`python -m unittest discover -s tests -v`

GitHub Actions validates syntax, JSON, and pure-Python tests. Running Home Assistant integration tests and end-to-end scheduling tests remains future work.

## Next
Timed Cycle execution, deadline persistence, overrides, verification and notifications, entities, full configuration UI, and HACS release.

## License
MIT

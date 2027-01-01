# Temperature-Aware Control

Experimental Home Assistant custom integration foundation.

## Current status

**Development scaffold only. Do not use to control equipment.**

The current configuration flow creates independent controller entries with a name and primary sensor. It does not create entities, schedule cycles, persist runtime deadlines, or control switches. These features are planned for later milestones.

## Developer installation

Copy `custom_components/temperature_aware_control` to your Home Assistant configuration directory, restart Home Assistant, and add **Temperature-Aware Control** under Settings > Devices & services. For development/testing only.

## Roadmap

1. Integration foundation and controller lifecycle
2. Temperature source and duration-band evaluation
3. Scheduling and timed-cycle execution
4. Persistent overrides and restart recovery
5. Switch verification, retries and notifications
6. Entities, tests, configuration UI and HACS release

## License

MIT

"""Temperature-Aware Control: environmental, scheduling and timed cycles."""
import logging
import voluptuous as vol
from datetime import datetime, timezone
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (async_track_state_change_event,
                                          async_track_point_in_utc_time, async_call_later)
from .const import (DOMAIN, CONF_PRIMARY_SENSOR, CONF_BACKUP_SENSOR,
                    CONF_BACKUP_ADJUSTMENT, CONF_BANDS, DEFAULT_BANDS,
                    CONF_INTERVAL, CONF_ALIGNMENT, CONF_STARTUP_DELAY,
                    DEFAULT_INTERVAL, DEFAULT_ALIGNMENT, DEFAULT_STARTUP_DELAY,
                    CONF_SWITCH, CONF_EXECUTION, CONF_VERIFY_DELAY, CONF_RETRIES, CONF_RETRY_DELAY, CONF_MOBILE_SERVICE)
from .environment import evaluate, validate_bands
from .scheduling import next_aligned, next_relative
from .cycle import TimedCycle
from .verification_diagnostic import Diagnostic, SCENARIOS
from .availability import SwitchAvailabilityMonitor
from .simulation import MODES as SIMULATION_MODES, masked, expires_at
from homeassistant.helpers.dispatcher import async_dispatcher_send
from .signals import controller_signal

PLATFORMS = ["sensor", "binary_sensor", "select", "number"]

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    async def set_override(call):
        entry_id = call.data['entry_id']
        record = hass.data[DOMAIN].get(entry_id)
        if not record or not record.get('cycle'):
            raise ValueError('No active Timed Cycle controller with that entry_id')
        await record['cycle'].async_set_override(call.data['mode'], call.data.get('hours'))
    hass.services.async_register(DOMAIN, 'set_override', set_override, schema=vol.Schema({
        vol.Required('entry_id'): str,
        vol.Required('mode'): vol.In(['automatic','force_on','force_off']),
        vol.Optional('hours'): vol.All(vol.Coerce(float), vol.Range(min=0.01,max=168)),
    }))
    async def run_verification_diagnostic(call):
        record = hass.data[DOMAIN].get(call.data['entry_id'])
        if not record or not record.get('diagnostic'):
            raise ValueError('No switch controller for this entry_id')
        await record['diagnostic'].start(call.data['scenario'])
    hass.services.async_register(DOMAIN, 'run_verification_diagnostic',
        run_verification_diagnostic, schema=vol.Schema({
            vol.Required('entry_id'): str,
            vol.Required('scenario'): vol.In(SCENARIOS),
        }))
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    settings = {**entry.data, **entry.options}
    bands = settings.get(CONF_BANDS, DEFAULT_BANDS)
    validate_bands(bands)
    primary = settings[CONF_PRIMARY_SENSOR]
    backup = settings.get(CONF_BACKUP_SENSOR)
    adjustment = float(settings.get(CONF_BACKUP_ADJUSTMENT, 0.0))
    interval = int(settings.get(CONF_INTERVAL, DEFAULT_INTERVAL))
    aligned = bool(settings.get(CONF_ALIGNMENT, DEFAULT_ALIGNMENT))
    startup_delay = int(settings.get(CONF_STARTUP_DELAY, DEFAULT_STARTUP_DELAY))
    if not 1 <= interval <= 1440 or (aligned and 1440 % interval) or not 0 <= startup_delay <= 600:
        raise ValueError('Invalid scheduling configuration')
    enabled = bool(settings.get(CONF_EXECUTION, False))
    switch = settings.get(CONF_SWITCH)
    if enabled and not switch:
        raise ValueError('Execution enabled without a switch')
    if enabled:
        for other in hass.config_entries.async_entries(DOMAIN):
            if other.entry_id != entry.entry_id and other.state.value == 'loaded' and ({**other.data, **other.options}).get(CONF_EXECUTION) and ({**other.data, **other.options}).get(CONF_SWITCH) == switch:
                raise ValueError('Controlled switch is already assigned to another loaded controller')
    hass.data.setdefault(DOMAIN, {})
    cycle = TimedCycle(hass, entry.entry_id, switch,
         verify_delay=settings.get(CONF_VERIFY_DELAY, 5),
         retries=settings.get(CONF_RETRIES, 2),
         retry_delay=settings.get(CONF_RETRY_DELAY, 5),
         mobile_service=settings.get(CONF_MOBILE_SERVICE) or None) if enabled else None
    signal = controller_signal(entry.entry_id)
    @callback
    def notify():
        async_dispatcher_send(hass, signal)
    if cycle:
        cycle.on_change = notify
    # Reconcile persisted cycle before registering future scheduled evaluations.
    if cycle:
        await cycle.async_initialize()
    stopped = False
    timer_cancel = None
    simulation_cancel = None
    hass.data[DOMAIN][entry.entry_id] = {'cycle': cycle, 'override_hours': 1.0, 'next_evaluation': None, 'environment': None, 'simulation_mode': 'normal', 'simulation_until': None}
    diagnostic = Diagnostic(hass, cycle, notify) if cycle else None
    hass.data[DOMAIN][entry.entry_id]['diagnostic'] = diagnostic
    availability_monitor = None
    if cycle:
        availability_monitor = SwitchAvailabilityMonitor(hass, switch, hass.data[DOMAIN][entry.entry_id], notify)
        availability_monitor.start()
    if diagnostic:
        await diagnostic.recover_marker()

    @callback
    def update():
        if stopped:
            return None
        def reading(entity_id, source):
            if masked(hass.data[DOMAIN][entry.entry_id]['simulation_mode'], source):
                return (None, None)
            state = hass.states.get(entity_id)
            return (state.state, state.attributes.get('unit_of_measurement')) if state else (None, None)
        result = evaluate(reading(primary,'primary'), reading(backup,'backup') if backup else None, adjustment, bands)
        previous = hass.data[DOMAIN][entry.entry_id].get('environment')
        hass.data[DOMAIN][entry.entry_id]['environment'] = result
        if result != previous:
            notify()
        _LOGGER.debug('Controller %s: %s', entry.title, result)
        return result

    @callback
    def expire_simulation(now):
        nonlocal simulation_cancel
        simulation_cancel = None
        if stopped:
            return
        record = hass.data[DOMAIN][entry.entry_id]
        record['simulation_mode'] = 'normal'
        record['simulation_until'] = None
        update()
        notify()

    @callback
    def set_simulation(mode):
        nonlocal simulation_cancel
        if stopped or cycle is not None:
            raise ValueError('Sensor simulation requires an evaluation-only controller')
        if mode not in SIMULATION_MODES:
            raise ValueError('Invalid sensor simulation mode')
        if simulation_cancel:
            simulation_cancel()
            simulation_cancel = None
        record = hass.data[DOMAIN][entry.entry_id]
        record['simulation_mode'] = mode
        record['simulation_until'] = None
        if mode != 'normal':
            deadline = expires_at(datetime.now(timezone.utc), 10)
            record['simulation_until'] = deadline
            simulation_cancel = async_track_point_in_utc_time(hass, expire_simulation, deadline)
        update()
        notify()

    hass.data[DOMAIN][entry.entry_id]['set_simulation'] = set_simulation

    @callback
    def sensor_changed(event):
        # Sensor changes update the decision but never start a cycle.
        update()

    async def scheduled_evaluation():
        if diagnostic and diagnostic.active:
            return
        result = update()
        if cycle and result is not None and result.duration_minutes is not None:
            await cycle.async_start(result.duration_minutes)

    @callback
    def schedule_next():
        nonlocal timer_cancel
        if stopped:
            return
        now = datetime.now(timezone.utc)
        deadline = next_aligned(now, interval) if aligned else next_relative(now, interval)
        hass.data[DOMAIN][entry.entry_id]['next_evaluation'] = deadline
        notify()
        timer_cancel = async_track_point_in_utc_time(hass, on_tick, deadline)

    @callback
    def on_tick(now):
        nonlocal timer_cancel
        timer_cancel = None
        if stopped:
            return
        # Next timer is installed immediately; serialized cycle lock rejects overlap.
        schedule_next()
        hass.async_create_task(scheduled_evaluation())

    @callback
    def on_startup(now):
        if stopped:
            return
        hass.async_create_task(scheduled_evaluation())
        if not aligned:
            if timer_cancel:
                timer_cancel()
            schedule_next()

    @callback
    def cleanup():
        nonlocal stopped, timer_cancel
        stopped = True
        if timer_cancel:
            timer_cancel()
            timer_cancel = None
        if simulation_cancel:
            simulation_cancel()
        if diagnostic:
            diagnostic.close()
        if availability_monitor:
            availability_monitor.close()
        # Cycle shutdown is awaited in async_unload_entry, not fire-and-forget.

    entry.async_on_unload(cleanup)
    entities = list(dict.fromkeys([primary] + ([backup] if backup else [])))
    entry.async_on_unload(async_track_state_change_event(hass, entities, sensor_changed))
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    update()
    schedule_next()
    entry.async_on_unload(async_call_later(hass, startup_delay, on_startup))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    record = hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
    cycle = record.get('cycle')
    if cycle and not await cycle.async_prepare_unload():
        # Do not unload a controller if OFF verification fails.
        return False
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    # ConfigEntry processes async_on_unload callbacks after successful unload.
    hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return True

"""Configuration flow for temperature evaluation (no switch control yet)."""
import json
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import (DOMAIN, CONF_CONTROLLER_NAME, CONF_PRIMARY_SENSOR,
                    CONF_BACKUP_SENSOR, CONF_BACKUP_ADJUSTMENT, CONF_BANDS, DEFAULT_BANDS,
                     CONF_INTERVAL, CONF_ALIGNMENT, CONF_STARTUP_DELAY,
                     DEFAULT_INTERVAL, DEFAULT_ALIGNMENT, DEFAULT_STARTUP_DELAY,
                     CONF_SWITCH, CONF_EXECUTION, CONF_VERIFY_DELAY, CONF_RETRIES, CONF_RETRY_DELAY, CONF_MOBILE_SERVICE)
from .environment import validate_bands

class TemperatureAwareControlConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        """Open editable settings for an existing controller."""
        return TemperatureAwareControlOptionsFlow()

    def __init__(self):
        self._values = {}

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            name = user_input[CONF_CONTROLLER_NAME].strip()
            if name:
                self._values.update(user_input)
                self._values[CONF_CONTROLLER_NAME] = name
                return await self.async_step_sources()
            return self.async_show_form(step_id='user', data_schema=self._identity_schema(), errors={'base':'invalid_name'})
        return self.async_show_form(step_id='user', data_schema=self._identity_schema())

    def _identity_schema(self):
        return vol.Schema({
            vol.Required(CONF_CONTROLLER_NAME): str,
            vol.Required(CONF_PRIMARY_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(domain='sensor', device_class='temperature')),
        })

    async def async_step_sources(self, user_input=None):
        if user_input is not None:
            if user_input.get(CONF_BACKUP_SENSOR) == self._values[CONF_PRIMARY_SENSOR]:
                return self.async_show_form(step_id='sources', data_schema=self._source_schema(), errors={'base':'same_sensor'})
            self._values.update(user_input)
            return await self.async_step_bands()
        return self.async_show_form(step_id='sources', data_schema=self._source_schema())

    def _source_schema(self):
        return vol.Schema({
            vol.Optional(CONF_BACKUP_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(domain='sensor', device_class='temperature')),
            vol.Optional(CONF_BACKUP_ADJUSTMENT, default=0.0): vol.All(vol.Coerce(float), vol.Range(min=-100,max=100)),
        })

    async def async_step_bands(self, user_input=None):
        if user_input is not None:
            try:
                bands = json.loads(user_input['bands_json'])
                validate_bands(bands)
            except (ValueError, TypeError, json.JSONDecodeError):
                return self.async_show_form(step_id='bands', data_schema=self._bands_schema(), errors={'base':'invalid_bands'})
            self._values[CONF_BANDS] = bands
            return await self.async_step_schedule()
        return self.async_show_form(step_id='bands', data_schema=self._bands_schema())

    def _bands_schema(self):
        return vol.Schema({vol.Required('bands_json', default=json.dumps(DEFAULT_BANDS)): selector.TextSelector(
            selector.TextSelectorConfig(multiline=True))})

    async def async_step_schedule(self, user_input=None):
        if user_input is not None:
            self._values.update(user_input)
            interval = self._values[CONF_INTERVAL]
            if self._values[CONF_ALIGNMENT] and 1440 % interval:
                return self.async_show_form(step_id='schedule', data_schema=self._schedule_schema(), errors={'base':'invalid_alignment'})
            return await self.async_step_equipment()
        return self.async_show_form(step_id='schedule', data_schema=self._schedule_schema())

    def _schedule_schema(self):
        return vol.Schema({
            vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=1,max=1440)),
            vol.Required(CONF_ALIGNMENT, default=DEFAULT_ALIGNMENT): bool,
            vol.Required(CONF_STARTUP_DELAY, default=DEFAULT_STARTUP_DELAY): vol.All(vol.Coerce(int), vol.Range(min=0,max=600)),
        })

    async def async_step_equipment(self, user_input=None):
        if user_input is not None:
            self._values.update(user_input)
            if self._values.get(CONF_EXECUTION) and not self._values.get(CONF_SWITCH):
                return self.async_show_form(step_id='equipment', data_schema=self._equipment_schema(), errors={'base':'switch_required'})
            return await self.async_step_reliability()
        return self.async_show_form(step_id='equipment', data_schema=self._equipment_schema())

    def _equipment_schema(self):
        return vol.Schema({
            vol.Optional(CONF_SWITCH): selector.EntitySelector(selector.EntitySelectorConfig(domain='switch')),
            vol.Required(CONF_EXECUTION, default=False): bool,
        })

    async def async_step_reliability(self, user_input=None):
        if user_input is not None:
            self._values.update(user_input)
            return self.async_create_entry(title=self._values[CONF_CONTROLLER_NAME], data=self._values)
        return self.async_show_form(step_id='reliability', data_schema=vol.Schema({
            vol.Required(CONF_VERIFY_DELAY, default=5): vol.All(vol.Coerce(int),vol.Range(min=1,max=60)),
            vol.Required(CONF_RETRIES, default=2): vol.All(vol.Coerce(int),vol.Range(min=0,max=5)),
            vol.Required(CONF_RETRY_DELAY, default=5): vol.All(vol.Coerce(int),vol.Range(min=1,max=60)),
            vol.Optional(CONF_MOBILE_SERVICE): str,
        }))


class TemperatureAwareControlOptionsFlow(config_entries.OptionsFlow):
    """Edit sensor, duration, scheduling and reliability options safely."""

    def __init__(self):
        self._values = {}

    def current(self, key, fallback=None):
        return self._values.get(key, self.config_entry.options.get(key,
                                self.config_entry.data.get(key, fallback)))

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            if user_input.get(CONF_BACKUP_SENSOR) == user_input[CONF_PRIMARY_SENSOR]:
                return self.async_show_form(step_id='init', data_schema=self._sources_schema(), errors={'base':'same_sensor'})
            self._values[CONF_PRIMARY_SENSOR] = user_input[CONF_PRIMARY_SENSOR]
            # Explicit None overrides any original backup sensor in entry.data.
            self._values[CONF_BACKUP_SENSOR] = user_input.get(CONF_BACKUP_SENSOR)
            self._values[CONF_BACKUP_ADJUSTMENT] = user_input[CONF_BACKUP_ADJUSTMENT]
            return await self.async_step_bands()
        return self.async_show_form(step_id='init', data_schema=self._sources_schema())

    def _sources_schema(self):
        primary = selector.EntitySelector(selector.EntitySelectorConfig(domain='sensor', device_class='temperature'))
        schema = {
            vol.Required(CONF_PRIMARY_SENSOR, default=self.current(CONF_PRIMARY_SENSOR)): primary,
            vol.Optional(CONF_BACKUP_ADJUSTMENT, default=self.current(CONF_BACKUP_ADJUSTMENT,0.0)): vol.All(vol.Coerce(float),vol.Range(min=-100,max=100)),
        }
        backup = self.current(CONF_BACKUP_SENSOR)
        if backup:
            schema[vol.Optional(CONF_BACKUP_SENSOR, default=backup)] = primary
        else:
            schema[vol.Optional(CONF_BACKUP_SENSOR)] = primary
        return vol.Schema(schema)

    async def async_step_bands(self, user_input=None):
        if user_input is not None:
            try:
                bands = json.loads(user_input['bands_json'])
                validate_bands(bands)
            except (ValueError, TypeError):
                return self.async_show_form(step_id='bands', data_schema=self._bands_schema(), errors={'base':'invalid_bands'})
            self._values[CONF_BANDS] = bands
            return await self.async_step_schedule()
        return self.async_show_form(step_id='bands', data_schema=self._bands_schema())

    def _bands_schema(self):
        return vol.Schema({vol.Required('bands_json', default=json.dumps(self.current(CONF_BANDS,DEFAULT_BANDS))):
            selector.TextSelector(selector.TextSelectorConfig(multiline=True))})

    async def async_step_schedule(self, user_input=None):
        if user_input is not None:
            if user_input[CONF_ALIGNMENT] and 1440 % user_input[CONF_INTERVAL]:
                return self.async_show_form(step_id='schedule', data_schema=self._schedule_schema(), errors={'base':'invalid_alignment'})
            self._values.update(user_input)
            return await self.async_step_equipment()
        return self.async_show_form(step_id='schedule', data_schema=self._schedule_schema())

    def _schedule_schema(self):
        return vol.Schema({
            vol.Required(CONF_INTERVAL, default=self.current(CONF_INTERVAL,DEFAULT_INTERVAL)): vol.All(vol.Coerce(int),vol.Range(min=1,max=1440)),
            vol.Required(CONF_ALIGNMENT, default=self.current(CONF_ALIGNMENT,DEFAULT_ALIGNMENT)): bool,
            vol.Required(CONF_STARTUP_DELAY, default=self.current(CONF_STARTUP_DELAY,DEFAULT_STARTUP_DELAY)): vol.All(vol.Coerce(int),vol.Range(min=0,max=600)),
        })

    async def async_step_equipment(self, user_input=None):
        """Allow safe switch reassignment while controller is completely idle."""
        if user_input is not None:
            new_switch = user_input[CONF_SWITCH]
            old_switch = self.current(CONF_SWITCH)
            if new_switch != old_switch:
                record = self.hass.data.get('temperature_aware_control', {}).get(self.config_entry.entry_id, {})
                cycle = record.get('cycle')
                if (cycle is None or cycle.state != 'idle' or cycle.deadline is not None
                        or cycle.override_mode != 'automatic' or cycle.shutdown_pending
                        or cycle.diagnostic_active):
                    return self.async_show_form(step_id='equipment',
                        data_schema=self._equipment_schema(), errors={'base': 'controller_not_idle'})
                old_state = self.hass.states.get(old_switch)
                new_state = self.hass.states.get(new_switch)
                if (old_state is None or old_state.state != 'off'
                        or new_state is None or new_state.state != 'off'):
                    return self.async_show_form(step_id='equipment',
                        data_schema=self._equipment_schema(), errors={'base': 'switch_must_be_off'})
                for other in self.hass.config_entries.async_entries('temperature_aware_control'):
                    other_settings = {**other.data, **other.options}
                    if (other.entry_id != self.config_entry.entry_id
                            and other_settings.get(CONF_EXECUTION, False)
                            and other_settings.get(CONF_SWITCH) == new_switch):
                        return self.async_show_form(step_id='equipment',
                            data_schema=self._equipment_schema(), errors={'base': 'switch_in_use'})
            self._values[CONF_SWITCH] = new_switch
            return await self.async_step_reliability()
        return self.async_show_form(step_id='equipment', data_schema=self._equipment_schema())

    def _equipment_schema(self):
        return vol.Schema({
            vol.Required(CONF_SWITCH, default=self.current(CONF_SWITCH)):
                selector.EntitySelector(selector.EntitySelectorConfig(domain='switch')),
        })

    async def async_step_reliability(self, user_input=None):
        if user_input is not None:
            self._values.update(user_input)
            # Explicit empty string disables an existing mobile notification service.
            self._values[CONF_MOBILE_SERVICE] = user_input.get(CONF_MOBILE_SERVICE,'').strip() or None
            return self.async_create_entry(title='', data={**self.config_entry.options, **self._values})
        return self.async_show_form(step_id='reliability', data_schema=self._reliability_schema())

    def _reliability_schema(self):
        schema = {
            vol.Required(CONF_VERIFY_DELAY, default=self.current(CONF_VERIFY_DELAY,5)): vol.All(vol.Coerce(int),vol.Range(min=1,max=60)),
            vol.Required(CONF_RETRIES, default=self.current(CONF_RETRIES,2)): vol.All(vol.Coerce(int),vol.Range(min=0,max=5)),
            vol.Required(CONF_RETRY_DELAY, default=self.current(CONF_RETRY_DELAY,5)): vol.All(vol.Coerce(int),vol.Range(min=1,max=60)),
            vol.Optional(CONF_MOBILE_SERVICE, default=self.current(CONF_MOBILE_SERVICE) or ''): str,
        }
        return vol.Schema(schema)

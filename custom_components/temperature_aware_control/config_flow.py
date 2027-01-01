"""Configuration flow for temperature evaluation (no switch control yet)."""
import json
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import (DOMAIN, CONF_CONTROLLER_NAME, CONF_PRIMARY_SENSOR,
                    CONF_BACKUP_SENSOR, CONF_BACKUP_ADJUSTMENT, CONF_BANDS, DEFAULT_BANDS)
from .environment import validate_bands

class TemperatureAwareControlConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
            return self.async_create_entry(title=self._values[CONF_CONTROLLER_NAME], data=self._values)
        return self.async_show_form(step_id='bands', data_schema=self._bands_schema())

    def _bands_schema(self):
        return vol.Schema({vol.Required('bands_json', default=json.dumps(DEFAULT_BANDS)): selector.TextSelector(
            selector.TextSelectorConfig(multiline=True))})

"""Minimal controller configuration flow."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import DOMAIN, CONF_CONTROLLER_NAME, CONF_PRIMARY_SENSOR

class TemperatureAwareControlConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure independent controller entries."""
    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Collect controller identity and primary temperature sensor."""
        if user_input is not None:
            return self.async_create_entry(
                title=user_input[CONF_CONTROLLER_NAME].strip(),
                data=user_input,
            )
        schema = vol.Schema({
            vol.Required(CONF_CONTROLLER_NAME): str,
            vol.Required(CONF_PRIMARY_SENSOR): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor")
            ),
        })
        return self.async_show_form(step_id="user", data_schema=schema)

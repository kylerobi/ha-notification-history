"""Config flow for Notification History."""

from typing import Any

import probatio as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .const import (
    CONF_MAX_ENTRIES,
    CONF_RETENTION_DAYS,
    CONF_SHOW_PANEL,
    DEFAULT_MAX_ENTRIES,
    DEFAULT_RETENTION_DAYS,
    DOMAIN,
)

SCHEMA = vol.Schema(
    {
        vol.Required(
            CONF_RETENTION_DAYS, default=DEFAULT_RETENTION_DAYS
        ): NumberSelector(
            NumberSelectorConfig(min=0, max=3650, step=1, mode=NumberSelectorMode.BOX)
        ),
        vol.Required(CONF_MAX_ENTRIES, default=DEFAULT_MAX_ENTRIES): NumberSelector(
            NumberSelectorConfig(
                min=10, max=10000, step=10, mode=NumberSelectorMode.BOX
            )
        ),
        vol.Required(CONF_SHOW_PANEL, default=True): BooleanSelector(),
    }
)


class NotificationHistoryConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Notification History."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how much to keep."""
        if user_input is not None:
            return self.async_create_entry(
                title="Notification History", data={}, options=user_input
            )
        return self.async_show_form(step_id="user", data_schema=SCHEMA)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return NotificationHistoryOptionsFlow()


class NotificationHistoryOptionsFlow(OptionsFlow):
    """Change the settings later."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                SCHEMA, self.config_entry.options
            ),
        )

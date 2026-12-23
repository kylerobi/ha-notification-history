"""Notification History: keeps every persistent notification after it's gone."""

from pathlib import Path

import probatio as vol

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_MAX_ENTRIES,
    CONF_RETENTION_DAYS,
    CONF_SHOW_PANEL,
    DEFAULT_MAX_ENTRIES,
    DEFAULT_RETENTION_DAYS,
    DOMAIN,
    MODULE_URL,
    PANEL_ELEMENT,
    PANEL_URL,
    STATIC_URL,
)
from .manager import STORAGE_VERSION, NotificationHistory
from .websocket import async_register_commands

type HistoryConfigEntry = ConfigEntry[NotificationHistory]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the parts that live for as long as Home Assistant runs."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), True)]
    )
    async_register_commands(hass)

    async def clear(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError("Notification History isn't set up")
        removed = entries[0].runtime_data.async_clear(call.data["older_than_days"])
        return {"removed": removed}

    async_register_admin_service(
        hass,
        DOMAIN,
        "clear",
        clear,
        vol.Schema({vol.Optional("older_than_days", default=0): cv.positive_int}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HistoryConfigEntry) -> bool:
    """Start recording."""
    history = NotificationHistory(
        hass,
        int(entry.options.get(CONF_RETENTION_DAYS, DEFAULT_RETENTION_DAYS)),
        int(entry.options.get(CONF_MAX_ENTRIES, DEFAULT_MAX_ENTRIES)),
    )
    await history.async_start()
    entry.runtime_data = history

    # Makes the dashboard card available without adding a resource by hand
    frontend.add_extra_js_url(hass, MODULE_URL)
    if entry.options.get(CONF_SHOW_PANEL, True):
        await panel_custom.async_register_panel(
            hass,
            PANEL_URL,
            PANEL_ELEMENT,
            sidebar_title="Notification History",
            sidebar_icon="mdi:bell-badge",
            module_url=MODULE_URL,
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: HistoryConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HistoryConfigEntry) -> bool:
    """Stop recording."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_stop()
    frontend.remove_extra_js_url(hass, MODULE_URL)
    frontend.async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: HistoryConfigEntry) -> None:
    """Delete the saved history when the integration is deleted."""
    await Store(hass, STORAGE_VERSION, DOMAIN).async_remove()

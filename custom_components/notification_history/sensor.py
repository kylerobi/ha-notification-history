"""Sensor with the number of notifications that are showing."""

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .manager import NotificationHistory


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[NotificationHistory],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensor."""
    async_add_entities([ActiveNotificationsSensor(entry)])


class ActiveNotificationsSensor(SensorEntity):
    """Number of notifications showing, plus the latest one's title."""

    _attr_should_poll = False
    _attr_translation_key = "active_notifications"
    _attr_has_entity_name = True

    def __init__(self, entry: ConfigEntry[NotificationHistory]) -> None:
        """Initialize the sensor."""
        self._history = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_active"

    async def async_added_to_hass(self) -> None:
        """Follow the history."""
        self.async_on_remove(self._history.async_listen(self.async_write_ha_state))

    @property
    def native_value(self) -> int:
        """Return the number of notifications showing."""
        return self._history.active_count

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the latest notification and the size of the history."""
        latest = self._history.entries[-1] if self._history.entries else None
        return {
            "latest_title": latest and latest["title"],
            "latest_time": latest and latest["last_at"],
            "recorded": len(self._history.entries),
        }

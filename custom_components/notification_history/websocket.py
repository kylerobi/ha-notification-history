"""Websocket commands used by the page and the card."""

from typing import Any

import probatio as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .manager import NotificationHistory


@callback
def async_register_commands(hass: HomeAssistant) -> None:
    """Register the commands."""
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_delete)
    websocket_api.async_register_command(hass, ws_clear)


def _history(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg_id: int
) -> NotificationHistory | None:
    if entries := hass.config_entries.async_loaded_entries(DOMAIN):
        return entries[0].runtime_data
    connection.send_error(
        msg_id, websocket_api.ERR_NOT_FOUND, "Notification History isn't set up"
    )
    return None


# Any signed-in user can read, the same as Home Assistant's own notifications.
@websocket_api.websocket_command(
    {
        vol.Required("type"): "notification_history/subscribe",
        vol.Optional("search", default=""): str,
        vol.Optional("active"): bool,
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=10000)),
    }
)
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send matching entries now and again after every change."""
    if (history := _history(hass, connection, msg["id"])) is None:
        return

    @callback
    def send() -> None:
        connection.send_message(
            websocket_api.event_message(
                msg["id"],
                history.async_query(msg["search"], msg.get("active"), msg["limit"]),
            )
        )

    connection.subscriptions[msg["id"]] = history.async_listen(send)
    connection.send_result(msg["id"])
    send()


@websocket_api.websocket_command(
    {vol.Required("type"): "notification_history/delete", vol.Required("entry_id"): str}
)
@websocket_api.require_admin
@callback
def ws_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete one entry."""
    if (history := _history(hass, connection, msg["id"])) is None:
        return
    connection.send_result(
        msg["id"], {"deleted": history.async_delete(msg["entry_id"])}
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "notification_history/clear"}
)
@websocket_api.require_admin
@callback
def ws_clear(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete everything that is no longer showing."""
    if (history := _history(hass, connection, msg["id"])) is None:
        return
    connection.send_result(msg["id"], {"removed": history.async_clear()})

"""Constants for Notification History."""

from typing import Final

DOMAIN: Final = "notification_history"
VERSION: Final = "0.1.1b5"

CONF_RETENTION_DAYS: Final = "retention_days"
CONF_MAX_ENTRIES: Final = "max_entries"
CONF_SHOW_PANEL: Final = "show_panel"

DEFAULT_RETENTION_DAYS: Final = 90
DEFAULT_MAX_ENTRIES: Final = 2000

PANEL_URL: Final = "notification-history"
PANEL_ELEMENT: Final = "notification-history-panel"
STATIC_URL: Final = "/notification_history_static"
MODULE_URL: Final = f"{STATIC_URL}/notification-history.js?v={VERSION}"

# Why an entry is no longer in the notification drawer
REASON_DISMISSED: Final = "dismissed"
REASON_REPLACED: Final = "replaced"
REASON_RESTART: Final = "restart"

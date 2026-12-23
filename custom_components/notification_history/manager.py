"""Records persistent notifications and keeps them on disk."""

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any, TypedDict

from homeassistant.components import persistent_notification as pn
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.ulid import ulid_now

from .const import DOMAIN, REASON_DISMISSED, REASON_REPLACED, REASON_RESTART

STORAGE_VERSION = 1
SAVE_DELAY = 5


class Entry(TypedDict):
    """One recorded notification. Times are UTC ISO strings."""

    id: str
    notification_id: str
    title: str | None
    message: str
    created_at: str
    last_at: str
    count: int
    ended_at: str | None
    reason: str | None


class NotificationHistory:
    """The recorded history, oldest entry first."""

    def __init__(
        self, hass: HomeAssistant, retention_days: int, max_entries: int
    ) -> None:
        """Initialize the history."""
        self._hass = hass
        self._retention_days = retention_days
        self._max_entries = max_entries
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, DOMAIN)
        self._listeners: set[Callable[[], None]] = set()
        self._unsubs: list[CALLBACK_TYPE] = []
        self.entries: list[Entry] = []

    async def async_start(self) -> None:
        """Load saved history and start recording."""
        if data := await self._store.async_load():
            self.entries = data["entries"]

        # No awaits from here on, so nothing slips in between reading the
        # current notifications and listening for new ones.
        current = dict(self._hass.data.get(pn.DOMAIN) or {})
        now = dt_util.utcnow().isoformat()
        known = set()
        for entry in self._active_entries():
            notification = current.get(entry["notification_id"])
            if notification and _created(notification) == entry["last_at"]:
                known.add(entry["notification_id"])
            else:
                # Home Assistant forgets its notifications when it restarts
                entry["ended_at"] = now
                entry["reason"] = REASON_RESTART
        for notification_id, notification in current.items():
            if notification_id not in known:
                self._record(notification)

        self._unsubs = [
            pn.async_register_callback(self._hass, self._handle_update),
            async_track_time_interval(
                self._hass, self._handle_interval, timedelta(hours=6)
            ),
        ]
        self._changed()

    async def async_stop(self) -> None:
        """Stop recording and save."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs = []
        await self._store.async_save(self._data())

    @property
    def active_count(self) -> int:
        """Return how many recorded notifications are still showing."""
        return len(self._active_entries())

    @callback
    def async_listen(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Call listener after every change."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    @callback
    def async_query(
        self, search: str = "", active: bool | None = None, limit: int = 50
    ) -> dict[str, Any]:
        """Return matching entries, newest first."""
        words = search.casefold().split()
        matches = [
            entry
            for entry in reversed(self.entries)
            if (active is None or (entry["ended_at"] is None) == active)
            and _matches(entry, words)
        ]
        return {
            "entries": matches[:limit],
            "matching": len(matches),
            "total": len(self.entries),
            "active": self.active_count,
        }

    @callback
    def async_delete(self, entry_id: str) -> bool:
        """Delete one entry that is no longer showing."""
        for index, entry in enumerate(self.entries):
            if entry["id"] == entry_id and entry["ended_at"] is not None:
                del self.entries[index]
                self._changed()
                return True
        return False

    @callback
    def async_clear(self, older_than_days: int = 0) -> int:
        """Delete entries that are no longer showing. Return how many."""
        cutoff = dt_util.utcnow() - timedelta(days=older_than_days)
        before = len(self.entries)
        self.entries = [
            entry
            for entry in self.entries
            if entry["ended_at"] is None or _parse(entry["last_at"]) > cutoff
        ]
        if removed := before - len(self.entries):
            self._changed()
        return removed

    def _active_entries(self) -> list[Entry]:
        return [entry for entry in self.entries if entry["ended_at"] is None]

    def _find_active(self, notification_id: str) -> Entry | None:
        for entry in reversed(self.entries):
            if (
                entry["ended_at"] is None
                and entry["notification_id"] == notification_id
            ):
                return entry
        return None

    @callback
    def _handle_update(
        self, update_type: pn.UpdateType, notifications: dict[str, pn.Notification]
    ) -> None:
        """Handle a notification being added, updated or removed."""
        for notification_id, notification in notifications.items():
            if update_type is pn.UpdateType.REMOVED:
                if entry := self._find_active(notification_id):
                    entry["ended_at"] = dt_util.utcnow().isoformat()
                    entry["reason"] = REASON_DISMISSED
            else:
                self._record(notification)
        self._changed()

    def _record(self, notification: pn.Notification) -> None:
        created = _created(notification)
        title = notification["title"]
        title = None if title is None else str(title)
        message = str(notification["message"])
        if previous := self._find_active(notification["notification_id"]):
            if previous["title"] == title and previous["message"] == message:
                # Sent again word for word: count it instead of listing it twice
                previous["count"] += 1
                previous["last_at"] = created
                return
            previous["ended_at"] = created
            previous["reason"] = REASON_REPLACED
        self.entries.append(
            {
                "id": ulid_now(),
                "notification_id": notification["notification_id"],
                "title": title,
                "message": message,
                "created_at": created,
                "last_at": created,
                "count": 1,
                "ended_at": None,
                "reason": None,
            }
        )

    @callback
    def _handle_interval(self, _now: datetime) -> None:
        self._changed()

    def _purge(self) -> None:
        """Apply the retention limits. Showing notifications are always kept."""
        if self._retention_days:
            cutoff = dt_util.utcnow() - timedelta(days=self._retention_days)
            self.entries = [
                entry
                for entry in self.entries
                if entry["ended_at"] is None or _parse(entry["last_at"]) > cutoff
            ]
        excess = len(self.entries) - self._max_entries
        if excess > 0:
            kept = []
            for entry in self.entries:
                if excess > 0 and entry["ended_at"] is not None:
                    excess -= 1
                else:
                    kept.append(entry)
            self.entries = kept

    def _data(self) -> dict[str, Any]:
        return {"entries": self.entries}

    @callback
    def _changed(self) -> None:
        self._purge()
        self._store.async_delay_save(self._data, SAVE_DELAY)
        for listener in list(self._listeners):
            listener()


def _created(notification: pn.Notification) -> str:
    return dt_util.as_utc(notification["created_at"]).isoformat()


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _matches(entry: Entry, words: list[str]) -> bool:
    if not words:
        return True
    text = (
        f"{entry['title'] or ''}\n{entry['message']}\n{entry['notification_id']}"
    ).casefold()
    return all(word in text for word in words)

"""Entity "Update event": hiện tin nhắn Zalo vừa nhận (giống Telegram bot)."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZaloBotConfigEntry
from .const import (
    DOMAIN,
    EVENT_MESSAGE_RECEIVED,
    EVENT_TYPES,
    PLATFORM_BROADCAST,
)

_ATTRIBUTES = ("chat_id", "chat_type", "user_id", "user_name", "text", "message_id")


def _to_event_type(event_name: str | None) -> str:
    """message.text.received -> message_text_received (không biết thì: unsupported)."""
    candidate = (event_name or "").replace(".", "_")
    return candidate if candidate in EVENT_TYPES else "message_unsupported_received"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZaloBotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    # Broadcast chỉ gửi, không có gì để nhận
    if entry.runtime_data.mode == PLATFORM_BROADCAST:
        return
    async_add_entities([ZaloBotUpdateEvent(entry)])


class ZaloBotUpdateEvent(EventEntity):
    """Bắn mỗi khi bot nhận tin từ một chat được phép."""

    _attr_has_entity_name = True
    _attr_translation_key = "update"
    _attr_event_types = EVENT_TYPES
    _attr_should_poll = False

    def __init__(self, entry: ZaloBotConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_update"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_MESSAGE_RECEIVED, self._handle_event)
        )

    @callback
    def _handle_event(self, event: Event) -> None:
        data = event.data
        if data.get("entry_id") != self._entry.entry_id:
            return
        attributes = {key: data[key] for key in _ATTRIBUTES if data.get(key) is not None}
        self._trigger_event(_to_event_type(data.get("event_name")), attributes)
        self.async_write_ha_state()

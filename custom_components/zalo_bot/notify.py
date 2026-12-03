"""Entity notify: mỗi "allowed chat ID" có một entity gửi tin tới chat đó."""

from __future__ import annotations

from homeassistant.components.notify import NotifyEntity
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ZaloBotConfigEntry
from .api import ZaloBotError
from .const import CONF_CHAT_ID, DOMAIN, SUBENTRY_TYPE_ALLOWED_CHAT


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ZaloBotConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    # Thiết bị cha (bot) đã được tạo trong async_setup_entry trước khi nạp platform
    parent_id = entry.runtime_data.device_id

    for subentry_id, subentry in entry.subentries.items():
        if subentry.subentry_type != SUBENTRY_TYPE_ALLOWED_CHAT:
            continue
        async_add_entities(
            [ZaloBotNotifyEntity(entry, subentry, parent_id)],
            config_subentry_id=subentry_id,
        )


class ZaloBotNotifyEntity(NotifyEntity):
    """Gửi thông báo tới một chat được phép."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(
        self,
        entry: ZaloBotConfigEntry,
        subentry: ConfigSubentry,
        parent_device_id: str | None,
    ) -> None:
        self._entry = entry
        self._chat_id: str = subentry.data[CONF_CHAT_ID]
        self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}"
        info = DeviceInfo(
            identifiers={(DOMAIN, subentry.subentry_id)},
            name=subentry.title,
            manufacturer="Zalo",
            model="Allowed chat ID",
        )
        if parent_device_id:
            # `via_device` (tuple identifier) đã bị thay bằng `via_device_id` (id thiết bị cha)
            info["via_device_id"] = parent_device_id
        self._attr_device_info = info

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        text = f"{title}\n{message}" if title else message
        try:
            await self._entry.runtime_data.client.send_message(self._chat_id, text)
        except ZaloBotError as err:
            raise HomeAssistantError(f"Gửi tin Zalo thất bại: {err}") from err

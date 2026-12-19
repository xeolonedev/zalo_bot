"""Tích hợp Zalo Bot cho Home Assistant."""

from __future__ import annotations

import asyncio
import hmac
import logging
import mimetypes
import os
import secrets
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any
from urllib.parse import urlsplit

import aiohttp
import voluptuous as vol
from aiohttp import web

from homeassistant.components import persistent_notification, webhook
from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError

from .audio import async_convert_to_aac
from .api import (
    ZaloBotAuthError,
    ZaloBotClient,
    ZaloBotConnectionError,
    ZaloBotError,
    _split_text,
)
from .const import (
    ATTR_ACTION,
    ATTR_CAMERA_ENTITY_ID,
    ATTR_CAPTION,
    ATTR_CHAT_ID,
    ATTR_CONFIG_ENTRY_ID,
    ATTR_FILE_NAME,
    ATTR_FILE_PATH,
    ATTR_FILE_URL,
    ATTR_MESSAGE,
    ATTR_PARSE_MODE,
    ATTR_PHOTO,
    ATTR_VOICE_URL,
    FILE_EXTENSIONS,
    MAX_FILE_NAME_LENGTH,
    MAX_FILE_UPLOAD_BYTES,
    MAX_IMAGE_BYTES,
    MAX_VOICE_BYTES,
    CHAT_ACTION_TYPING,
    CHAT_ACTIONS,
    CONF_AGENT_ID,
    CONF_ASSIST,
    CONF_ASSIST_USER_ID,
    CONF_BOT_TOKEN,
    CONF_CHAT_ID,
    CONF_PLATFORM,
    CONF_WEBHOOK_BASE_URL,
    CONF_WEBHOOK_ID,
    CONF_WEBHOOK_SECRET,
    DOMAIN,
    EVENT_MESSAGE_RECEIVED,
    PLATFORM_BROADCAST,
    PLATFORM_POLLING,
    PARSE_MODES,
    PLATFORM_WEBHOOKS,
    SERVICE_SEND_CHAT_ACTION,
    SERVICE_SEND_MESSAGE,
    SERVICE_SEND_FILE,
    SERVICE_SEND_PHOTO,
    SERVICE_SEND_VOICE,
    SUBENTRY_TYPE_ALLOWED_CHAT,
    WEBHOOK_SECRET_HEADER,
)
from .formatting import html_to_plain, markdown_to_zalo_html

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.EVENT, Platform.NOTIFY]

# Các khoá của ô "chọn mục tiêu" (target) trong giao diện: chọn notify entity / thiết bị của chat
_TARGET_KEYS = ("entity_id", "device_id", "area_id", "floor_id", "label_id")
_TARGET_FIELDS = {
    vol.Optional(key): vol.All(cv.ensure_list, [cv.string]) for key in _TARGET_KEYS
}

SEND_MESSAGE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CHAT_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Required(ATTR_MESSAGE): cv.string,
        vol.Optional(ATTR_PARSE_MODE): vol.In(PARSE_MODES),
        **_TARGET_FIELDS,
    }
)
SEND_PHOTO_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CHAT_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_PHOTO): cv.url,
        vol.Optional(ATTR_CAMERA_ENTITY_ID): cv.entity_id,
        vol.Optional(ATTR_FILE_PATH): cv.string,
        vol.Optional(ATTR_CAPTION): cv.string,
        **_TARGET_FIELDS,
    }
)
SEND_FILE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CHAT_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_FILE_URL): cv.url,
        vol.Optional(ATTR_FILE_PATH): cv.string,
        vol.Optional(ATTR_FILE_NAME): vol.All(cv.string, vol.Length(max=MAX_FILE_NAME_LENGTH)),
        vol.Optional(ATTR_CAPTION): cv.string,
        **_TARGET_FIELDS,
    }
)
SEND_VOICE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CHAT_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_VOICE_URL): cv.url,
        vol.Optional(ATTR_FILE_PATH): cv.string,
        **_TARGET_FIELDS,
    }
)
SEND_CHAT_ACTION_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_CHAT_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(ATTR_ACTION, default=CHAT_ACTION_TYPING): vol.In(CHAT_ACTIONS),
        **_TARGET_FIELDS,
    }
)


@dataclass
class ZaloBotRuntimeData:
    """Dữ liệu runtime gắn với config entry."""

    client: ZaloBotClient
    bot_info: dict[str, Any]
    mode: str = ""  # chế độ thực sự đang chạy (webhooks có thể rơi về polling)
    device_id: str | None = None  # id thiết bị cha (bot) trong device registry
    poll_task: asyncio.Task | None = None
    webhook_id: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


type ZaloBotConfigEntry = ConfigEntry[ZaloBotRuntimeData]


def allowed_chat_ids(entry: ConfigEntry) -> list[str]:
    """Danh sách chat_id được phép (mỗi subentry "allowed chat ID" là một chat)."""
    return [
        sub.data[CONF_CHAT_ID]
        for sub in entry.subentries.values()
        if sub.subentry_type == SUBENTRY_TYPE_ALLOWED_CHAT
    ]


# ---------------------------------------------------------------- vòng đời


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """v1 (bản 0.1/0.2: mode + allowed_chat_ids trong options) -> v2 (platform + subentry)."""
    if entry.version > 2:
        return False

    if entry.version == 1:
        legacy_mode = entry.options.get("mode", PLATFORM_POLLING)
        platform = PLATFORM_WEBHOOKS if legacy_mode == "webhook" else PLATFORM_POLLING

        chat_ids = [
            item.strip()
            for item in (entry.options.get("allowed_chat_ids") or "").split(",")
            if item.strip()
        ]
        default_chat = (entry.data.get("default_chat_id") or "").strip()
        if default_chat and default_chat not in chat_ids:
            chat_ids.insert(0, default_chat)

        data = {k: v for k, v in entry.data.items() if k != "default_chat_id"}
        data[CONF_PLATFORM] = platform
        data[CONF_WEBHOOK_BASE_URL] = entry.options.get("webhook_base_url", "")
        hass.config_entries.async_update_entry(entry, data=data, options={}, version=2)

        for chat_id in chat_ids:
            hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=MappingProxyType({CONF_CHAT_ID: chat_id}),
                    subentry_type=SUBENTRY_TYPE_ALLOWED_CHAT,
                    title=chat_id,
                    unique_id=chat_id,
                ),
            )
        _LOGGER.info("Đã nâng cấp cấu hình Zalo Bot lên v2 (%d chat được phép)", len(chat_ids))

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> bool:
    """Khởi tạo một bot."""
    session = async_get_clientsession(hass)
    client = ZaloBotClient(session, entry.data[CONF_BOT_TOKEN])

    try:
        bot_info = await client.get_me()
    except ZaloBotAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except ZaloBotConnectionError as err:
        raise ConfigEntryNotReady(str(err)) from err
    except ZaloBotError as err:
        _LOGGER.warning("getMe lỗi: %s", err)
        bot_info = {}

    runtime = ZaloBotRuntimeData(client=client, bot_info=bot_info)
    entry.runtime_data = runtime

    platform = entry.data[CONF_PLATFORM]
    if platform == PLATFORM_WEBHOOKS:
        if not await _async_start_webhook(hass, entry):
            _LOGGER.warning("Không bật được webhook, tạm thời dùng polling")
            await _async_start_polling(hass, entry)
    elif platform == PLATFORM_POLLING:
        await _async_start_polling(hass, entry)
    else:
        runtime.mode = PLATFORM_BROADCAST
        # Broadcast chỉ gửi: gỡ webhook cũ (nếu có) để Zalo không gọi vào URL chết
        try:
            await client.delete_webhook()
        except ZaloBotError as err:
            _LOGGER.debug("deleteWebhook (broadcast) lỗi: %s", err)

    # Thiết bị cha của bot; các chat được phép là thiết bị con
    bot_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        manufacturer="Zalo",
        model=runtime.mode.capitalize(),
        entry_type=dr.DeviceEntryType.SERVICE,
    )
    runtime.device_id = bot_device.id  # để các thiết bị chat gắn vào bằng via_device_id

    _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Thêm/xoá chat được phép hoặc đổi cấu hình -> nạp lại
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> bool:
    """Gỡ bot."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        runtime = entry.runtime_data
        if runtime.poll_task:
            runtime.poll_task.cancel()
        if runtime.webhook_id:
            webhook.async_unregister(hass, runtime.webhook_id)
        if not hass.config_entries.async_loaded_entries(DOMAIN):
            hass.services.async_remove(DOMAIN, SERVICE_SEND_MESSAGE)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_PHOTO)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_CHAT_ACTION)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_VOICE)
            hass.services.async_remove(DOMAIN, SERVICE_SEND_FILE)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> None:
    """Khi xoá bot: gỡ webhook phía Zalo để Zalo không gọi vào URL đã chết."""
    if entry.data.get(CONF_PLATFORM) != PLATFORM_WEBHOOKS:
        return
    client = ZaloBotClient(async_get_clientsession(hass), entry.data[CONF_BOT_TOKEN])
    try:
        await client.delete_webhook()
    except ZaloBotError as err:
        _LOGGER.debug("deleteWebhook khi xoá entry lỗi: %s", err)


async def _async_entry_updated(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


# ---------------------------------------------------------------- polling


async def _async_start_polling(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> None:
    runtime = entry.runtime_data
    # getUpdates và webhook loại trừ nhau: phải xoá webhook thì getUpdates mới trả dữ liệu
    try:
        await runtime.client.delete_webhook()
    except ZaloBotAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except ZaloBotError as err:
        _LOGGER.warning("deleteWebhook lỗi: %s", err)

    runtime.mode = PLATFORM_POLLING
    runtime.poll_task = entry.async_create_background_task(
        hass, _poll_loop(hass, entry), name=f"{DOMAIN}_poll_{entry.entry_id}"
    )


async def _poll_loop(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> None:
    """Long-poll getUpdates và bắn event lên bus."""
    client = entry.runtime_data.client
    backoff = 1
    _LOGGER.info("Bắt đầu polling Zalo Bot (%d chat được phép)", len(allowed_chat_ids(entry)))

    while True:
        try:
            updates = await client.get_updates()
            backoff = 1
        except asyncio.CancelledError:
            raise
        except ZaloBotAuthError:
            _LOGGER.error("Token Zalo Bot không còn hợp lệ, dừng polling")
            entry.async_start_reauth(hass)
            return
        except ZaloBotConnectionError as err:
            _LOGGER.warning("getUpdates mất kết nối: %s (thử lại sau %ss)", err, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15)
            continue
        except ZaloBotError as err:
            _LOGGER.warning(
                "getUpdates lỗi %s: %s (thử lại sau %ss)", err.code, err, backoff
            )
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 15)
            continue

        for update in updates:
            _LOGGER.debug("Nhận update từ Zalo: %s", update)
            _handle_update(hass, entry, update)


# ---------------------------------------------------------------- webhook


def _ensure_webhook_credentials(
    hass: HomeAssistant, entry: ZaloBotConfigEntry
) -> tuple[str, str]:
    """Lấy (webhook_id, secret); tự sinh và lưu vào entry.data nếu chưa có.

    Gọi trước khi đăng ký update listener nên không gây reload.
    """
    webhook_id = entry.data.get(CONF_WEBHOOK_ID)
    secret = entry.data.get(CONF_WEBHOOK_SECRET)
    if webhook_id and secret:
        return webhook_id, secret

    webhook_id = webhook_id or webhook.async_generate_id()
    secret = secret or secrets.token_hex(24)  # 48 ký tự hex, nằm trong khoảng 8-256 của Zalo
    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, CONF_WEBHOOK_ID: webhook_id, CONF_WEBHOOK_SECRET: secret},
    )
    return webhook_id, secret


def _make_webhook_handler(entry: ZaloBotConfigEntry, secret: str):
    """Tạo handler nhận POST từ Zalo."""

    async def _handle(
        hass: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        sent = request.headers.get(WEBHOOK_SECRET_HEADER, "")
        if not hmac.compare_digest(sent.encode(), secret.encode()):
            _LOGGER.warning("Webhook Zalo bị từ chối: sai secret token")
            return web.json_response({"message": "Unauthorized"}, status=403)

        try:
            body = await request.json()
        except ValueError:
            return web.json_response({"message": "Bad request"}, status=400)

        # Zalo gửi dạng {"ok": true, "result": {"message": {...}, "event_name": "..."}}
        update = body.get("result", body) if isinstance(body, dict) else None
        if isinstance(update, dict):
            _LOGGER.debug("Webhook nhận update từ Zalo: %s", update)
            _handle_update(hass, entry, update)

        return web.json_response({"message": "Success"})

    return _handle


async def _async_start_webhook(hass: HomeAssistant, entry: ZaloBotConfigEntry) -> bool:
    """Đăng ký webhook với Zalo. Trả về False nếu không bật được."""
    runtime = entry.runtime_data
    webhook_id, secret = _ensure_webhook_credentials(hass, entry)

    base_url = (entry.data.get(CONF_WEBHOOK_BASE_URL) or "").strip()
    if base_url:
        url = f"{base_url.rstrip('/')}/api/webhook/{webhook_id}"
    else:
        try:
            url = webhook.async_generate_url(
                hass, webhook_id, allow_internal=False, allow_ip=False
            )
        except NoURLAvailableError:
            _LOGGER.error(
                "Webhooks cần URL HTTPS công khai nhưng Home Assistant chưa có External URL "
                "(hoặc Nabu Casa). Hãy điền 'Webhook base URL' trong Cấu hình lại."
            )
            return False

    if not url.startswith("https://"):
        _LOGGER.error("Zalo chỉ chấp nhận webhook HTTPS, URL hiện tại không phải HTTPS")
        return False

    # Phải đăng ký handler trước vì Zalo thử gọi URL ngay khi setWebhook
    webhook.async_register(
        hass,
        DOMAIN,
        f"Zalo Bot {entry.title}",
        webhook_id,
        _make_webhook_handler(entry, secret),
        allowed_methods=["POST"],
    )

    try:
        result = await runtime.client.set_webhook(url, secret)
    except ZaloBotError as err:
        webhook.async_unregister(hass, webhook_id)
        _LOGGER.error("setWebhook thất bại: %s", err)
        return False

    verification = (result or {}).get("verification") or {}
    if verification.get("ok") is False:
        webhook.async_unregister(hass, webhook_id)
        _LOGGER.error(
            "Zalo không gọi được webhook (%s, HTTP %s): %s",
            verification.get("outcome"),
            verification.get("status_code"),
            verification.get("hint"),
        )
        return False

    runtime.mode = PLATFORM_WEBHOOKS
    runtime.webhook_id = webhook_id
    _LOGGER.info("Đã bật webhook Zalo Bot (%d chat được phép)", len(allowed_chat_ids(entry)))
    _LOGGER.debug("Webhook URL: %s", url)
    return True


# ---------------------------------------------------------------- nhận tin


def _handle_update(
    hass: HomeAssistant, entry: ZaloBotConfigEntry, update: dict[str, Any]
) -> None:
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    chat_id = str(chat.get("id", ""))

    if not chat_id:
        return

    if chat_id not in allowed_chat_ids(entry):
        user_name = sender.get("display_name") or "?"
        _LOGGER.warning(
            "Bỏ qua tin nhắn từ chat chưa được cho phép: chat_id=%s (%s)", chat_id, user_name
        )
        persistent_notification.async_create(
            hass,
            f"**{user_name}** vừa nhắn cho bot nhưng chat này chưa được cho phép.\n\n"
            f"Chat ID: `{chat_id}`\n\n"
            "Để cho phép: Settings → Devices & Services → Zalo Bot → "
            "**Add allowed chat ID**, rồi dán Chat ID ở trên.",
            title="Zalo Bot: chat chưa được cho phép",
            notification_id=f"{DOMAIN}_{entry.entry_id}_{chat_id}",
        )
        return

    # Bus event (có cả "raw") và entity "Update event" đều lấy từ đây
    hass.bus.async_fire(
        EVENT_MESSAGE_RECEIVED,
        {
            "entry_id": entry.entry_id,
            "event_name": update.get("event_name"),
            "chat_id": chat_id,
            "chat_type": chat.get("chat_type"),
            "user_id": str(sender.get("id", "")),
            "user_name": sender.get("display_name"),
            "text": message.get("text"),
            "message_id": message.get("message_id"),
            "raw": update,
        },
    )

    # Chat bật "Trả lời bằng Assist": chuyển tin văn bản cho conversation agent
    text = (message.get("text") or "").strip()
    if text and update.get("event_name") in (None, "message.text.received"):
        for subentry in entry.subentries.values():
            if (
                subentry.subentry_type == SUBENTRY_TYPE_ALLOWED_CHAT
                and subentry.data.get(CONF_CHAT_ID) == chat_id
                and subentry.data.get(CONF_ASSIST)
            ):
                entry.async_create_background_task(
                    hass,
                    _async_assist_reply(
                        hass,
                        entry,
                        chat_id,
                        text,
                        subentry.data.get(CONF_AGENT_ID) or None,
                        subentry.data.get(CONF_ASSIST_USER_ID) or None,
                    ),
                    name=f"{DOMAIN}_assist_{chat_id}",
                )
                break


async def _async_assist_reply(
    hass: HomeAssistant,
    entry: ZaloBotConfigEntry,
    chat_id: str,
    text: str,
    agent_id: str | None,
    user_id: str | None = None,
) -> None:
    """Hỏi Assist / AI rồi gửi câu trả lời về đúng chat.

    `user_id`: tài khoản HA mà Assist chạy dưới danh nghĩa. Cần khi agent bật công cụ chỉ dành cho
    quản trị viên (ví dụ "Home Assistant" của Gemini), nếu không Home Assistant báo `Unauthorized`.
    """
    from homeassistant.components import conversation  # noqa: PLC0415

    # Hiện "đang nhập..." trong lúc Assist xử lý (lỗi ở đây không quan trọng)
    try:
        await entry.runtime_data.client.send_chat_action(chat_id, CHAT_ACTION_TYPING)
    except ZaloBotError as err:
        _LOGGER.debug("sendChatAction lỗi: %s", err)

    if user_id and await hass.auth.async_get_user(user_id) is None:
        _LOGGER.warning("Tài khoản %s đã chọn cho Assist không còn tồn tại, chạy không gắn người dùng", user_id)
        user_id = None

    try:
        result = await conversation.async_converse(
            hass,
            text=text,
            conversation_id=f"{DOMAIN}_{chat_id}",  # giữ mạch hội thoại theo từng chat
            context=Context(user_id=user_id),
            language=hass.config.language,
            agent_id=agent_id,
        )
        speech = (result.response.speech or {}).get("plain", {}).get("speech", "")
    except Exception:  # noqa: BLE001 - agent lỗi không được làm hỏng vòng nhận tin
        _LOGGER.exception("Assist xử lý tin nhắn Zalo thất bại")
        speech = "Xin lỗi, Assist gặp lỗi khi xử lý tin nhắn này."

    if not speech:
        return
    # AI hay trả lời bằng Markdown (**đậm**, "* mục", `code`...) mà Zalo không hiểu hết: đổi sang HTML Zalo hỗ trợ
    client = entry.runtime_data.client
    for part in _split_text(speech, 1500):
        formatted = markdown_to_zalo_html(part)
        if not formatted:
            continue
        try:
            await client.send_message(chat_id, formatted, parse_mode="html")
        except ZaloBotError as err:
            _LOGGER.debug("Gửi bản có định dạng thất bại (%s), gửi lại dạng văn bản thường", err)
            try:
                await client.send_message(chat_id, html_to_plain(formatted))
            except ZaloBotError as err2:
                _LOGGER.warning("Gửi câu trả lời của Assist tới %s thất bại: %s", chat_id, err2)
                return


# ---------------------------------------------------------------- services


def _get_entry(hass: HomeAssistant, call: ServiceCall) -> ZaloBotConfigEntry:
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise HomeAssistantError("Chưa có bot Zalo nào được cấu hình")
    if entry_id := call.data.get(ATTR_CONFIG_ENTRY_ID):
        for entry in entries:
            if entry.entry_id == entry_id:
                return entry
        raise HomeAssistantError(f"Không tìm thấy bot với config_entry_id {entry_id}")
    return entries[0]


async def _async_resolve_targets(
    hass: HomeAssistant, call: ServiceCall
) -> list[tuple[ZaloBotConfigEntry, str]]:
    """Trả về danh sách (bot, chat_id) cần gửi tới.

    Nguồn, theo thứ tự cộng dồn:
    1. Ô chọn mục tiêu: notify entity / thiết bị của các chat đã thêm (Add allowed chat ID).
    2. Trường chat_id nhập tay (hữu ích cho template như {{ trigger.event.data.chat_id }}).
    Nếu cả hai đều trống thì dùng chat được phép đầu tiên của bot.
    """
    targets: list[tuple[ZaloBotConfigEntry, str]] = []

    # 1) Chọn từ danh sách chat đã cấu hình. Tự đọc từ registry (không dùng hàm helper
    #    của HA vì tên và vị trí của nó thay đổi giữa các phiên bản).
    ent_reg = er.async_get(hass)
    reg_entries: list[er.RegistryEntry] = []
    for entity_id in call.data.get("entity_id") or []:
        if (reg_entry := ent_reg.async_get(entity_id)) is not None:
            reg_entries.append(reg_entry)
    for device_id in call.data.get("device_id") or []:
        reg_entries.extend(er.async_entries_for_device(ent_reg, device_id))

    for reg_entry in reg_entries:
        if reg_entry.platform != DOMAIN:
            continue
        entry = hass.config_entries.async_get_entry(reg_entry.config_entry_id or "")
        if (
            entry is None
            or entry.state is not ConfigEntryState.LOADED
            or not reg_entry.config_subentry_id
        ):
            continue  # bỏ qua entity không phải của một chat (ví dụ "Update event")
        subentry = entry.subentries.get(reg_entry.config_subentry_id)
        if subentry is None or subentry.subentry_type != SUBENTRY_TYPE_ALLOWED_CHAT:
            continue
        pair = (entry, subentry.data[CONF_CHAT_ID])
        if pair not in targets:
            targets.append(pair)

    # 2) chat_id nhập tay
    if manual := call.data.get(ATTR_CHAT_ID):
        entry = _get_entry(hass, call)
        for chat_id in manual:
            if (entry, chat_id) not in targets:
                targets.append((entry, chat_id))

    # 3) Không chọn gì: chat được phép đầu tiên
    if not targets:
        entry = _get_entry(hass, call)
        allowed = allowed_chat_ids(entry)
        if not allowed:
            raise HomeAssistantError(
                "Chưa chọn chat nào và bot chưa có chat được phép (Add allowed chat ID)"
            )
        targets.append((entry, allowed[0]))

    return targets


async def _async_photo_source(
    hass: HomeAssistant, call: ServiceCall
) -> tuple[str | None, dict[str, Any] | None]:
    """Trả về (url, None) nếu gửi bằng URL, hoặc (None, file) nếu tải ảnh lên Zalo.

    file = {"data": bytes, "filename": str, "content_type": str}.
    """
    sources = [
        key
        for key in (ATTR_PHOTO, ATTR_CAMERA_ENTITY_ID, ATTR_FILE_PATH)
        if call.data.get(key)
    ]
    if len(sources) != 1:
        raise HomeAssistantError(
            "Provide exactly one of: photo (URL), camera_entity_id, file_path"
        )
    if sources[0] == ATTR_PHOTO:
        return call.data[ATTR_PHOTO], None

    if sources[0] == ATTR_CAMERA_ENTITY_ID:
        from homeassistant.components import camera  # noqa: PLC0415

        try:
            image = await camera.async_get_image(hass, call.data[ATTR_CAMERA_ENTITY_ID])
        except HomeAssistantError as err:
            raise HomeAssistantError(f"Could not get a snapshot from the camera: {err}") from err
        content_type, data = image.content_type, image.content
        filename = f"{call.data[ATTR_CAMERA_ENTITY_ID].split('.')[-1]}.jpg"
    else:
        path = call.data[ATTR_FILE_PATH]
        if not hass.config.is_allowed_path(path):
            raise HomeAssistantError(
                f"{path} is not allowed. Add its folder to allowlist_external_dirs in configuration.yaml"
            )

        def _read() -> bytes:
            with open(path, "rb") as file:
                return file.read(MAX_IMAGE_BYTES + 1)

        try:
            data = await hass.async_add_executor_job(_read)
        except OSError as err:
            raise HomeAssistantError(f"Could not read {path}: {err}") from err
        content_type = mimetypes.guess_type(path)[0] or ""
        filename = os.path.basename(path)

    if not content_type.startswith("image/"):
        raise HomeAssistantError(f"The source is not an image ({content_type or 'unknown type'})")
    if len(data) > MAX_IMAGE_BYTES:
        raise HomeAssistantError("The image is larger than 10 MB")
    return None, {"data": data, "filename": filename, "content_type": content_type}


async def _async_voice_source(
    hass: HomeAssistant, call: ServiceCall
) -> tuple[str | None, dict[str, Any] | None]:
    """Trả về (url, None) hoặc (None, file) cho sendVoice.

    Zalo chỉ nhận AAC. File .aac / URL .aac được dùng nguyên; định dạng khác (mp3, wav, ogg,
    m4a, flac...) được đổi sang AAC bằng ffmpeg rồi tải lên.
    """
    sources = [key for key in (ATTR_VOICE_URL, ATTR_FILE_PATH) if call.data.get(key)]
    if len(sources) != 1:
        raise HomeAssistantError("Provide exactly one of: voice_url, file_path")

    if sources[0] == ATTR_VOICE_URL:
        url = call.data[ATTR_VOICE_URL]
        if not url.lower().startswith("https://"):
            raise HomeAssistantError("voice_url must be a public HTTPS link")
        if urlsplit(url).path.lower().endswith(".aac"):
            return url, None  # Zalo tự tải
        session = async_get_clientsession(hass)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                resp.raise_for_status()
                data = await resp.content.read(MAX_VOICE_BYTES + 1)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(f"Could not download {url}: {err}") from err
        if len(data) > MAX_VOICE_BYTES:
            raise HomeAssistantError("The audio file is larger than 16 MB")
        aac = await async_convert_to_aac(hass, data=data)
        return None, {"data": aac, "filename": "voice.aac"}

    path = call.data[ATTR_FILE_PATH]
    if not hass.config.is_allowed_path(path):
        raise HomeAssistantError(
            f"{path} is not allowed. Add its folder to allowlist_external_dirs in configuration.yaml"
        )
    base = os.path.splitext(os.path.basename(path))[0] or "voice"

    def _read() -> bytes:
        with open(path, "rb") as file:
            return file.read(MAX_VOICE_BYTES + 1)

    if path.lower().endswith(".aac"):
        try:
            data = await hass.async_add_executor_job(_read)
        except OSError as err:
            raise HomeAssistantError(f"Could not read {path}: {err}") from err
        if len(data) > MAX_VOICE_BYTES:
            raise HomeAssistantError("The audio file is larger than 16 MB")
        return None, {"data": data, "filename": f"{base}.aac"}

    if not await hass.async_add_executor_job(os.path.isfile, path):
        raise HomeAssistantError(f"File not found: {path}")
    aac = await async_convert_to_aac(hass, path=path)
    if len(aac) > MAX_VOICE_BYTES:
        raise HomeAssistantError("The converted audio is larger than 16 MB")
    return None, {"data": aac, "filename": f"{base}.aac"}


async def _async_file_source(
    hass: HomeAssistant, call: ServiceCall
) -> tuple[str | None, str | None, bytes | None]:
    """Trả về (file_url, file_name, data) cho sendFile. Phải có đúng một trong file_url / file_path."""
    sources = [key for key in (ATTR_FILE_URL, ATTR_FILE_PATH) if call.data.get(key)]
    if len(sources) != 1:
        raise HomeAssistantError("Provide exactly one of: file_url, file_path")
    name: str | None = call.data.get(ATTR_FILE_NAME)

    def _check_extension(candidate: str) -> None:
        if not candidate.lower().endswith(FILE_EXTENSIONS):
            raise HomeAssistantError(
                f"Zalo does not support this file type ({candidate}). Supported: "
                + ", ".join(FILE_EXTENSIONS)
            )

    if sources[0] == ATTR_FILE_URL:
        url = call.data[ATTR_FILE_URL]
        if not url.lower().startswith("https://"):
            raise HomeAssistantError("file_url must be a public HTTPS link straight to the file")
        url_name = os.path.basename(urlsplit(url).path)
        if name:
            _check_extension(name)
        elif os.path.splitext(url_name)[1]:
            _check_extension(url_name)
        return url, name, None

    path = call.data[ATTR_FILE_PATH]
    if not hass.config.is_allowed_path(path):
        raise HomeAssistantError(
            f"{path} is not allowed. Add its folder to allowlist_external_dirs in configuration.yaml"
        )
    name = name or os.path.basename(path)
    _check_extension(name)

    def _read() -> bytes | None:
        if not os.path.isfile(path):
            return None
        if os.path.getsize(path) > MAX_FILE_UPLOAD_BYTES:
            raise ValueError
        with open(path, "rb") as file:
            return file.read()

    try:
        data = await hass.async_add_executor_job(_read)
    except ValueError as err:
        raise HomeAssistantError("The file is larger than 50 MB") from err
    except OSError as err:
        raise HomeAssistantError(f"Could not read {path}: {err}") from err
    if data is None:
        raise HomeAssistantError(f"File not found: {path}")
    return None, name, data


def _async_register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SEND_MESSAGE):
        return

    async def handle_send_message(call: ServiceCall) -> None:
        for entry, chat_id in await _async_resolve_targets(hass, call):
            try:
                await entry.runtime_data.client.send_message(
                    chat_id, call.data[ATTR_MESSAGE], call.data.get(ATTR_PARSE_MODE)
                )
            except ZaloBotError as err:
                raise HomeAssistantError(f"Gửi tin Zalo tới {chat_id} thất bại: {err}") from err

    async def handle_send_photo(call: ServiceCall) -> None:
        targets = await _async_resolve_targets(hass, call)
        url, file = await _async_photo_source(hass, call)  # chụp/đọc ảnh một lần
        for entry, chat_id in targets:
            try:
                await entry.runtime_data.client.send_photo(
                    chat_id, url, call.data.get(ATTR_CAPTION), **(file or {})
                )
            except ZaloBotError as err:
                raise HomeAssistantError(f"Gửi ảnh Zalo tới {chat_id} thất bại: {err}") from err

    async def handle_send_voice(call: ServiceCall) -> None:
        targets = await _async_resolve_targets(hass, call)
        url, file = await _async_voice_source(hass, call)
        for entry, chat_id in targets:
            try:
                await entry.runtime_data.client.send_voice(chat_id, url, **(file or {}))
            except ZaloBotError as err:
                raise HomeAssistantError(
                    f"Gửi tin thoại Zalo tới {chat_id} thất bại: {err}"
                ) from err

    async def handle_send_file(call: ServiceCall) -> None:
        targets = await _async_resolve_targets(hass, call)
        url, name, data = await _async_file_source(hass, call)
        for entry, chat_id in targets:
            try:
                await entry.runtime_data.client.send_file(
                    chat_id, url, call.data.get(ATTR_CAPTION), name, data=data
                )
            except ZaloBotError as err:
                raise HomeAssistantError(f"Gửi tệp Zalo tới {chat_id} thất bại: {err}") from err

    async def handle_send_chat_action(call: ServiceCall) -> None:
        for entry, chat_id in await _async_resolve_targets(hass, call):
            try:
                await entry.runtime_data.client.send_chat_action(chat_id, call.data[ATTR_ACTION])
            except ZaloBotError as err:
                raise HomeAssistantError(
                    f"Gửi trạng thái Zalo tới {chat_id} thất bại: {err}"
                ) from err

    hass.services.async_register(
        DOMAIN, SERVICE_SEND_MESSAGE, handle_send_message, schema=SEND_MESSAGE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SEND_VOICE, handle_send_voice, schema=SEND_VOICE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SEND_FILE, handle_send_file, schema=SEND_FILE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_CHAT_ACTION,
        handle_send_chat_action,
        schema=SEND_CHAT_ACTION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SEND_PHOTO, handle_send_photo, schema=SEND_PHOTO_SCHEMA
    )

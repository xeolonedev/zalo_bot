"""Config flow cho Zalo Bot (cách dùng tương tự Telegram bot của Home Assistant)."""

from __future__ import annotations

import re
import secrets
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.components import webhook
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.selector import (
    selector,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ZaloBotAuthError, ZaloBotClient, ZaloBotConnectionError, ZaloBotError
from .const import (
    CONF_AGENT_ID,
    CONF_ASSIST,
    CONF_ASSIST_USER_ID,
    CONF_BOT_TOKEN,
    CONF_CHAT_ID,
    CONF_NAME,
    CONF_PLATFORM,
    CONF_WEBHOOK_BASE_URL,
    CONF_WEBHOOK_ID,
    CONF_WEBHOOK_SECRET,
    DOMAIN,
    PLATFORM_BROADCAST,
    PLATFORM_POLLING,
    PLATFORM_WEBHOOKS,
    SUBENTRY_TYPE_ALLOWED_CHAT,
)

# Zalo yêu cầu secret_token dài 8-256 ký tự; giới hạn ký tự để an toàn khi đi qua HTTP header
_SECRET_RE = re.compile(r"^[A-Za-z0-9_-]{8,256}$")


def _platform_schema(default: str, *, with_token: bool) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(CONF_PLATFORM, default=default): SelectSelector(
            SelectSelectorConfig(
                options=[PLATFORM_BROADCAST, PLATFORM_POLLING, PLATFORM_WEBHOOKS],
                translation_key="platform",
                mode=SelectSelectorMode.LIST,
            )
        )
    }
    if with_token:
        fields[vol.Required(CONF_BOT_TOKEN)] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
    return vol.Schema(fields)


def _webhook_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(
                CONF_WEBHOOK_BASE_URL, default=defaults.get(CONF_WEBHOOK_BASE_URL, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            vol.Required(
                CONF_WEBHOOK_SECRET, default=defaults.get(CONF_WEBHOOK_SECRET, "")
            ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        }
    )


def _default_base_url(hass: HomeAssistant) -> str:
    """Domain HTTPS công khai hiện tại của Home Assistant (External URL hoặc Nabu Casa)."""
    try:
        return get_url(hass, allow_internal=False, allow_ip=False, require_ssl=True)
    except NoURLAvailableError:
        return ""


def _new_secret() -> str:
    return secrets.token_hex(24)  # 48 ký tự hex


def _validate_webhook_input(user_input: Mapping[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    if not (user_input.get(CONF_WEBHOOK_BASE_URL) or "").strip().startswith("https://"):
        errors[CONF_WEBHOOK_BASE_URL] = "invalid_url"
    if not _SECRET_RE.match((user_input.get(CONF_WEBHOOK_SECRET) or "").strip()):
        errors[CONF_WEBHOOK_SECRET] = "invalid_secret"
    return errors


def _clean_base_url(value: str) -> str:
    return value.strip().rstrip("/")


class ZaloBotConfigFlow(ConfigFlow, domain=DOMAIN):
    """Thêm bot bằng token từ bot.zaloplatforms.com."""

    VERSION = 2

    def __init__(self) -> None:
        self._token = ""
        self._title = "Zalo Bot"

    async def _validate(self, token: str) -> tuple[dict[str, Any] | None, str | None]:
        client = ZaloBotClient(async_get_clientsession(self.hass), token)
        try:
            info = await client.get_me()
        except ZaloBotAuthError:
            return None, "invalid_auth"
        except ZaloBotConnectionError:
            return None, "cannot_connect"
        except ZaloBotError:
            return None, "unknown"
        return info, None

    # ------------------------------------------------------------ thêm bot

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        platform = PLATFORM_POLLING

        if user_input is not None:
            platform = user_input[CONF_PLATFORM]
            token = user_input[CONF_BOT_TOKEN].strip()
            info, error = await self._validate(token)
            if error:
                errors["base"] = error
            else:
                bot_id = str((info or {}).get("id") or token.split(":")[0])
                await self.async_set_unique_id(bot_id)
                self._abort_if_unique_id_configured()
                self._token = token
                self._title = (info or {}).get("display_name") or "Zalo Bot"

                if platform == PLATFORM_WEBHOOKS:
                    return await self.async_step_webhooks()
                return self.async_create_entry(
                    title=self._title,
                    data={CONF_BOT_TOKEN: token, CONF_PLATFORM: platform},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_platform_schema(platform, with_token=True),
            errors=errors,
            description_placeholders={"bot_platform_url": "https://bot.zaloplatforms.com"},
        )

    async def async_step_webhooks(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Hộp thoại cấu hình webhook: URL công khai + khoá bí mật."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_webhook_input(user_input)
            if not errors:
                return self.async_create_entry(
                    title=self._title,
                    data={
                        CONF_BOT_TOKEN: self._token,
                        CONF_PLATFORM: PLATFORM_WEBHOOKS,
                        CONF_WEBHOOK_BASE_URL: _clean_base_url(user_input[CONF_WEBHOOK_BASE_URL]),
                        CONF_WEBHOOK_SECRET: user_input[CONF_WEBHOOK_SECRET].strip(),
                        CONF_WEBHOOK_ID: webhook.async_generate_id(),
                    },
                )

        defaults = user_input or {
            CONF_WEBHOOK_BASE_URL: _default_base_url(self.hass),
            CONF_WEBHOOK_SECRET: _new_secret(),
        }
        return self.async_show_form(
            step_id="webhooks",
            data_schema=_webhook_schema(defaults),
            errors=errors,
        )

    # ------------------------------------------------------- cấu hình lại

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Đổi platform (Broadcast / Polling / Webhooks)."""
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            if user_input[CONF_PLATFORM] == PLATFORM_WEBHOOKS:
                return await self.async_step_reconfigure_webhooks()
            return self.async_update_reload_and_abort(
                entry, data_updates={CONF_PLATFORM: user_input[CONF_PLATFORM]}
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_platform_schema(
                entry.data.get(CONF_PLATFORM, PLATFORM_POLLING), with_token=False
            ),
        )

    async def async_step_reconfigure_webhooks(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Hộp thoại webhook khi cấu hình lại."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = _validate_webhook_input(user_input)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_PLATFORM: PLATFORM_WEBHOOKS,
                        CONF_WEBHOOK_BASE_URL: _clean_base_url(user_input[CONF_WEBHOOK_BASE_URL]),
                        CONF_WEBHOOK_SECRET: user_input[CONF_WEBHOOK_SECRET].strip(),
                    },
                )

        defaults = user_input or {
            CONF_WEBHOOK_BASE_URL: entry.data.get(CONF_WEBHOOK_BASE_URL)
            or _default_base_url(self.hass),
            CONF_WEBHOOK_SECRET: entry.data.get(CONF_WEBHOOK_SECRET) or _new_secret(),
        }
        return self.async_show_form(
            step_id="reconfigure_webhooks",
            data_schema=_webhook_schema(defaults),
            errors=errors,
        )

    # ------------------------------------------------------------- reauth

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_BOT_TOKEN].strip()
            _, error = await self._validate(token)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    self._get_reauth_entry(),
                    data_updates={CONF_BOT_TOKEN: token},
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_BOT_TOKEN): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_TYPE_ALLOWED_CHAT: AllowedChatSubentryFlowHandler}


async def _async_user_options(hass: HomeAssistant) -> list[dict[str, str]]:
    """Danh sách tài khoản Home Assistant (đang hoạt động, không phải tài khoản hệ thống)."""
    users = await hass.auth.async_get_users()
    return [
        {"value": user.id, "label": f"{user.name or user.id}{' (admin)' if user.is_admin else ''}"}
        for user in users
        if user.is_active and not user.system_generated
    ]


def _chat_schema(
    defaults: Mapping[str, Any], with_chat_id: bool, user_options: list[dict[str, str]]
) -> vol.Schema:
    """Form của một chat được phép (có bật/tắt Assist)."""
    fields: dict[Any, Any] = {}
    if with_chat_id:
        fields[vol.Required(CONF_CHAT_ID)] = str
    fields[vol.Optional(CONF_NAME, default=defaults.get(CONF_NAME, ""))] = str
    fields[vol.Optional(CONF_ASSIST, default=defaults.get(CONF_ASSIST, False))] = bool
    agent_key = (
        vol.Optional(CONF_AGENT_ID, description={"suggested_value": defaults[CONF_AGENT_ID]})
        if defaults.get(CONF_AGENT_ID)
        else vol.Optional(CONF_AGENT_ID)
    )
    fields[agent_key] = selector({"conversation_agent": {}})
    user_key = (
        vol.Optional(
            CONF_ASSIST_USER_ID, description={"suggested_value": defaults[CONF_ASSIST_USER_ID]}
        )
        if defaults.get(CONF_ASSIST_USER_ID)
        else vol.Optional(CONF_ASSIST_USER_ID)
    )
    fields[user_key] = SelectSelector(
        SelectSelectorConfig(options=user_options, mode=SelectSelectorMode.DROPDOWN)
    )
    return vol.Schema(fields)


class AllowedChatSubentryFlowHandler(ConfigSubentryFlow):
    """Nút "Add allowed chat ID": mỗi chat là một mục con có entity notify riêng."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            chat_id = user_input[CONF_CHAT_ID].strip()
            if not chat_id:
                errors[CONF_CHAT_ID] = "invalid_chat_id"
            elif any(
                sub.subentry_type == SUBENTRY_TYPE_ALLOWED_CHAT
                and sub.data[CONF_CHAT_ID] == chat_id
                for sub in self._get_entry().subentries.values()
            ):
                return self.async_abort(reason="already_configured")
            else:
                title = (user_input.get(CONF_NAME) or "").strip() or chat_id
                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_CHAT_ID: chat_id,
                        CONF_ASSIST: user_input.get(CONF_ASSIST, False),
                        CONF_AGENT_ID: user_input.get(CONF_AGENT_ID) or "",
                        CONF_ASSIST_USER_ID: user_input.get(CONF_ASSIST_USER_ID) or "",
                    },
                    unique_id=chat_id,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_chat_schema(
                {}, with_chat_id=True, user_options=await _async_user_options(self.hass)
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Sửa tên / bật tắt Assist của một chat đã thêm."""
        subentry = self._get_reconfigure_subentry()

        if user_input is not None:
            title = (user_input.get(CONF_NAME) or "").strip() or subentry.data[CONF_CHAT_ID]
            return self.async_update_and_abort(
                self._get_entry(),
                subentry,
                title=title,
                data={
                    **subentry.data,
                    CONF_ASSIST: user_input.get(CONF_ASSIST, False),
                    CONF_AGENT_ID: user_input.get(CONF_AGENT_ID) or "",
                    CONF_ASSIST_USER_ID: user_input.get(CONF_ASSIST_USER_ID) or "",
                },
            )

        defaults = {
            CONF_NAME: subentry.title if subentry.title != subentry.data[CONF_CHAT_ID] else "",
            CONF_ASSIST: subentry.data.get(CONF_ASSIST, False),
            CONF_AGENT_ID: subentry.data.get(CONF_AGENT_ID, ""),
            CONF_ASSIST_USER_ID: subentry.data.get(CONF_ASSIST_USER_ID, ""),
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_chat_schema(
                defaults, with_chat_id=False, user_options=await _async_user_options(self.hass)
            ),
        )

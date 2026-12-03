"""Chẩn đoán cho Zalo Bot (nút "Tải xuống chẩn đoán")."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import ZaloBotConfigEntry
from .const import (
    CONF_BOT_TOKEN,
    CONF_CHAT_ID,
    CONF_WEBHOOK_BASE_URL,
    CONF_WEBHOOK_ID,
    CONF_WEBHOOK_SECRET,
)

TO_REDACT = {
    CONF_BOT_TOKEN,
    CONF_CHAT_ID,
    CONF_WEBHOOK_BASE_URL,
    CONF_WEBHOOK_ID,
    CONF_WEBHOOK_SECRET,
    "unique_id",
    "title",
    "id",
    "display_name",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ZaloBotConfigEntry
) -> dict[str, Any]:
    runtime = entry.runtime_data
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "runtime": {
            "mode_running": runtime.mode,
            "poll_task_running": bool(runtime.poll_task and not runtime.poll_task.done()),
            "webhook_registered": runtime.webhook_id is not None,
            "bot_info": async_redact_data(runtime.bot_info, TO_REDACT),
        },
    }

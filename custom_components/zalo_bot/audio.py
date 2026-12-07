"""Đổi âm thanh bất kỳ (mp3, wav, ogg, m4a, flac...) sang AAC bằng ffmpeg của Home Assistant."""

from __future__ import annotations

import asyncio

from homeassistant.components.ffmpeg import get_ffmpeg_manager
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

CONVERT_TIMEOUT = 60  # giây


async def async_convert_to_aac(
    hass: HomeAssistant, *, path: str | None = None, data: bytes | None = None
) -> bytes:
    """Đổi sang AAC (ADTS, mono). Truyền `path` (đọc trực tiếp) hoặc `data` (qua stdin)."""
    binary = get_ffmpeg_manager(hass).binary
    source = path if path is not None else "pipe:0"
    cmd = [
        binary, "-hide_banner", "-loglevel", "error",
        "-i", source,
        "-vn", "-ac", "1", "-c:a", "aac", "-b:a", "64k",
        "-f", "adts", "pipe:1",
    ]  # fmt: skip
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE if path is None else asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as err:
        raise HomeAssistantError(
            "ffmpeg was not found. Install ffmpeg or set its path in the ffmpeg integration"
        ) from err

    try:
        out, err_out = await asyncio.wait_for(
            proc.communicate(data if path is None else None), CONVERT_TIMEOUT
        )
    except TimeoutError as err:
        proc.kill()
        raise HomeAssistantError("Converting the audio took too long") from err

    if proc.returncode != 0 or not out:
        detail = err_out.decode(errors="replace").strip()[-300:]
        raise HomeAssistantError(f"ffmpeg could not convert the audio: {detail}")
    return out

"""Async client cho Zalo Bot API (https://bot.zaloplatforms.com/docs)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from .const import API_BASE_URL, LONG_POLL_TIMEOUT, MAX_CAPTION_LENGTH, MAX_MESSAGE_LENGTH

_LOGGER = logging.getLogger(__name__)


def _split_text(text: str, limit: int) -> list[str]:
    """Cắt text thành các phần không quá `limit` ký tự, ưu tiên cắt ở cuối dòng.

    Cắt ở cuối dòng để hạn chế làm gãy thẻ định dạng (Markdown/HTML) giữa hai tin.
    """
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    rest = text
    while len(rest) > limit:
        cut = rest.rfind("\n", 0, limit)
        if cut > 0:
            parts.append(rest[:cut])
            rest = rest[cut + 1 :]  # bỏ luôn dấu xuống dòng ở chỗ cắt
        else:  # không có dòng mới hợp lý thì cắt cứng
            parts.append(rest[:limit])
            rest = rest[limit:]
    if rest:
        parts.append(rest)
    return parts


class ZaloBotError(Exception):
    """Lỗi chung từ Zalo Bot API."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


class ZaloBotAuthError(ZaloBotError):
    """Token sai hoặc bị thu hồi."""


class ZaloBotConnectionError(ZaloBotError):
    """Không kết nối được tới Zalo."""


class ZaloBotTimeoutError(ZaloBotConnectionError):
    """Hết thời gian chờ (bình thường với long-poll khi không có tin mới)."""


class ZaloBotClient:
    """Client tối giản: getMe, getUpdates, sendMessage, sendPhoto, deleteWebhook."""

    def __init__(self, session: aiohttp.ClientSession, token: str) -> None:
        self._session = session
        self._token = token

    def _url(self, method: str) -> str:
        # Định dạng: https://bot-api.zaloplatforms.com/bot{token}/{method}
        # Tên method phân biệt hoa thường.
        return f"{API_BASE_URL}/bot{self._token}/{method}"

    async def _call(
        self,
        method: str,
        payload: dict[str, Any] | None = None,
        *,
        form: aiohttp.FormData | None = None,
        timeout: float = 15,
    ) -> Any:
        # form: multipart/form-data (tải file lên); mặc định gửi JSON
        body: dict[str, Any] = {"data": form} if form is not None else {"json": payload or {}}
        try:
            async with self._session.post(
                self._url(method),
                timeout=aiohttp.ClientTimeout(total=timeout),
                **body,
            ) as resp:
                try:
                    data = await resp.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError) as err:
                    raise ZaloBotError(f"Phản hồi không phải JSON (HTTP {resp.status})") from err
        except asyncio.TimeoutError as err:
            raise ZaloBotTimeoutError("Hết thời gian chờ Zalo") from err
        except aiohttp.ClientError as err:
            raise ZaloBotConnectionError(str(err)) from err

        if not isinstance(data, dict):
            raise ZaloBotError("Phản hồi không hợp lệ từ Zalo")

        if data.get("ok") is False:
            code = data.get("error_code")
            desc = data.get("description", "Lỗi không xác định")
            if code in (401, 403) or "token" in str(desc).lower():
                raise ZaloBotAuthError(desc, code)
            raise ZaloBotError(desc, code)

        return data.get("result", data)

    async def get_me(self) -> dict[str, Any]:
        """Kiểm tra token, trả về thông tin bot."""
        return await self._call("getMe")

    async def delete_webhook(self) -> None:
        """getUpdates và webhook loại trừ nhau, phải xoá webhook trước khi poll."""
        await self._call("deleteWebhook")

    async def set_webhook(self, url: str, secret_token: str) -> dict[str, Any]:
        """Đăng ký webhook. url phải là HTTPS công khai, secret 8-256 ký tự.

        Kết quả có thể chứa `verification` (Zalo thử gọi URL ngay khi đăng ký).
        """
        return await self._call(
            "setWebhook", {"url": url, "secret_token": secret_token}, timeout=30
        )

    async def get_updates(self) -> list[dict[str, Any]]:
        """Long-poll. Có thể trả 1 object hoặc 1 list tuỳ phiên bản API."""
        try:
            result = await self._call(
                "getUpdates",
                {"timeout": LONG_POLL_TIMEOUT},
                timeout=LONG_POLL_TIMEOUT + 10,
            )
        except ZaloBotTimeoutError:
            return []
        except ZaloBotError as err:
            # Hết thời gian chờ phía server (408) nghĩa là không có tin mới
            if err.code == 408:
                return []
            raise
        _LOGGER.debug("getUpdates raw result: %s", result)
        if not result:
            return []
        if isinstance(result, dict):
            # Một số phản hồi trả thẳng 1 update
            return [result] if ("message" in result or "event_name" in result) else []
        return list(result)

    async def send_message(
        self, chat_id: str, text: str, parse_mode: str | None = None
    ) -> dict[str, Any]:
        """Gửi tin nhắn text, tự cắt thành nhiều phần nếu vượt giới hạn.

        parse_mode: "markdown" hoặc "html" (None = văn bản thường).
        """
        last: dict[str, Any] = {}
        for chunk in _split_text(text, MAX_MESSAGE_LENGTH):
            payload: dict[str, Any] = {"chat_id": chat_id, "text": chunk}
            if parse_mode:
                payload["parse_mode"] = parse_mode
            last = await self._call("sendMessage", payload)
        return last

    async def send_photo(
        self,
        chat_id: str,
        photo_url: str | None = None,
        caption: str | None = None,
        *,
        data: bytes | None = None,
        filename: str = "photo.jpg",
        content_type: str = "image/jpeg",
    ) -> dict[str, Any]:
        """Gửi ảnh: từ URL (JSON) hoặc tải file lên (multipart/form-data)."""
        caption = caption[:MAX_CAPTION_LENGTH] if caption else None
        if data is not None:
            form = aiohttp.FormData()
            form.add_field("chat_id", chat_id)
            if caption:
                form.add_field("caption", caption)
            form.add_field("photo", data, filename=filename, content_type=content_type)
            return await self._call("sendPhoto", form=form, timeout=60)

        payload: dict[str, Any] = {"chat_id": chat_id, "photo": photo_url}
        if caption:
            payload["caption"] = caption
        return await self._call("sendPhoto", payload)

    async def send_chat_action(self, chat_id: str, action: str = "typing") -> None:
        """Hiện trạng thái tạm thời của bot (ví dụ "đang nhập...")."""
        await self._call("sendChatAction", {"chat_id": chat_id, "action": action})

    async def send_voice(
        self,
        chat_id: str,
        voice_url: str | None = None,
        *,
        data: bytes | None = None,
        filename: str = "voice.aac",
    ) -> dict[str, Any]:
        """Gửi tin nhắn thoại (.aac): từ URL (JSON) hoặc tải file lên (multipart)."""
        if data is not None:
            form = aiohttp.FormData()
            form.add_field("chat_id", chat_id)
            form.add_field("voice", data, filename=filename, content_type="audio/aac")
            return await self._call("sendVoice", form=form, timeout=60)
        return await self._call("sendVoice", {"chat_id": chat_id, "voice_url": voice_url})

    async def send_file(
        self,
        chat_id: str,
        file_url: str | None = None,
        caption: str | None = None,
        file_name: str | None = None,
        *,
        data: bytes | None = None,
    ) -> dict[str, Any]:
        """Gửi tệp: từ URL (JSON) hoặc tải lên (multipart). Phải có đúng một trong hai."""
        caption = caption[:MAX_CAPTION_LENGTH] if caption else None
        if data is not None:
            form = aiohttp.FormData()
            form.add_field("chat_id", chat_id)
            if caption:
                form.add_field("caption", caption)
            if file_name:
                form.add_field("file_name", file_name)
            form.add_field(
                "file",
                data,
                filename=file_name or "file",
                content_type="application/octet-stream",
            )
            return await self._call("sendFile", form=form, timeout=180)

        payload: dict[str, Any] = {"chat_id": chat_id, "file_url": file_url}
        if caption:
            payload["caption"] = caption
        if file_name:
            payload["file_name"] = file_name
        return await self._call("sendFile", payload, timeout=60)

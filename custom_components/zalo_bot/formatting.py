"""Đổi Markdown do AI trả về sang HTML mà Zalo hỗ trợ (<b>, <i>, <s>).

Zalo chỉ hiểu đậm, nghiêng và gạch ngang. Gạch đầu dòng, tiêu đề, `code`, link... không được hỗ trợ nên được
đổi sang dạng chữ đơn giản. Dùng HTML (đã escape) thay vì Markdown của Zalo để dấu `_` trong tên entity
(ví dụ light.phong_khach) không bị hiểu nhầm thành chữ nghiêng.
"""

from __future__ import annotations

import html
import re

_FENCE = re.compile(r"^\s*```.*$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
_BULLET = re.compile(r"^(\s*)[*+\-]\s+")
_RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_QUOTE = re.compile(r"^\s{0,3}>\s?")
_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)")
_BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_STRIKE = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
_ITALIC_STAR = re.compile(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])")
_ITALIC_UNDER = re.compile(r"(?<![\w_])_(?![\s_])(.+?)(?<![\s_])_(?![\w_])")
_TAG = re.compile(r"<[^>]+>")


def markdown_to_zalo_html(text: str) -> str:
    """Trả về chuỗi HTML an toàn để gửi với parse_mode="html"."""
    out: list[str] = []
    in_fence = False
    for raw in text.replace("\r\n", "\n").split("\n"):
        if _FENCE.match(raw):  # bỏ dòng ``` , giữ nguyên nội dung bên trong
            in_fence = not in_fence
            continue
        if in_fence:
            out.append(html.escape(raw, quote=False))
            continue
        if _RULE.match(raw):
            continue
        line = html.escape(raw, quote=False)
        line = _QUOTE.sub("", line)
        if heading := _HEADING.match(line):
            line = f"**{heading.group(1)}**"
        else:
            line = _BULLET.sub(lambda m: f"{m.group(1)}• ", line)

        # `code` giữ nguyên chữ, không áp dụng định dạng bên trong
        codes: list[str] = []

        def _stash(match: re.Match[str]) -> str:
            codes.append(match.group(1))
            return f"\x00{len(codes) - 1}\x00"

        line = _CODE_SPAN.sub(_stash, line)
        line = _LINK.sub(r"\1 (\2)", line)
        line = _BOLD.sub(r"<b>\2</b>", line)
        line = _STRIKE.sub(r"<s>\1</s>", line)
        line = _ITALIC_STAR.sub(r"<i>\1</i>", line)
        line = _ITALIC_UNDER.sub(r"<i>\1</i>", line)
        line = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], line)
        out.append(line)
    return "\n".join(out).strip()


def html_to_plain(text: str) -> str:
    """Bỏ thẻ HTML, dùng khi Zalo từ chối bản có định dạng."""
    return html.unescape(_TAG.sub("", text))

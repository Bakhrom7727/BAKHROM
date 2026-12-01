"""Yo'nalish shablonini to'ldirish.

O'zgaruvchilar: {text} {phone} {footer} {direction} {source} {date}
Qoidalar:
- Shablon va footer HTML bo'lishi mumkin (<b>, <a href>), manba matni esa escape qilinadi.
- Qatordagi barcha o'zgaruvchilar bo'sh bo'lsa, o'sha qator tushib qoladi (masalan telefon kiritilmagan).
- Natija Telegram limitiga sig'maguncha {text} qisqartiriladi.
"""
from __future__ import annotations

import html
import re
from string import Formatter

CAPTION_LIMIT = 1024
MESSAGE_LIMIT = 4096
KNOWN_VARS = {"text", "phone", "footer", "direction", "source", "date"}


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def _render_lines(template: str, values: dict[str, str]) -> str:
    out = []
    for line in template.split("\n"):
        names = [f for _, f, _, _ in Formatter().parse(line) if f]
        if names and all(not values.get(n) for n in names if n in KNOWN_VARS) and any(n in KNOWN_VARS for n in names):
            continue
        try:
            out.append(line.format_map(_SafeDict(values)))
        except (ValueError, IndexError):
            out.append(line)
    text = "\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def validate_template(template: str) -> str | None:
    """Xato bo'lsa xabar matnini qaytaradi."""
    try:
        names = {f for _, f, _, _ in Formatter().parse(template) if f}
    except ValueError as e:
        return f"Shablon xato: {e}"
    unknown = names - KNOWN_VARS
    if unknown:
        return "Noma'lum o'zgaruvchi: " + ", ".join("{" + u + "}" for u in sorted(unknown))
    if "text" not in names:
        return "Shablonda {text} bo'lishi shart"
    return None


def render(
    template: str,
    *,
    text: str,
    phone: str | None = None,
    footer: str | None = None,
    direction: str = "",
    source: str = "",
    date: str = "",
    has_media: bool = True,
) -> str:
    limit = CAPTION_LIMIT if has_media else MESSAGE_LIMIT
    values = {
        "text": html.escape(text or ""),
        "phone": html.escape(phone or ""),
        "footer": footer or "",
        "direction": html.escape(direction),
        "source": html.escape(source),
        "date": date,
    }
    result = _render_lines(template, values)
    if len(result) <= limit:
        return result
    # {text} ni qisqartiramiz
    overflow = len(result) - limit + 1
    body = text or ""
    cut = max(0, len(body) - overflow - 1)
    body = body[:cut].rstrip()
    # so'z o'rtasida kesmaslik
    if " " in body[-30:]:
        body = body[: body.rfind(" ")]
    values["text"] = html.escape(body) + "…"
    result = _render_lines(template, values)
    return result[:limit]

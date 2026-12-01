from __future__ import annotations

from dataclasses import dataclass


@dataclass
class FilterConfig:
    require_media: bool = False
    min_text_len: int = 0
    stop_words: list[str] | None = None
    required_words: list[str] | None = None


def check(cfg: FilterConfig, original_text: str, cleaned_text: str, media_count: int) -> str | None:
    """Post o'tmasa sababini qaytaradi, o'tsa None."""
    low = (original_text or "").lower()
    if cfg.require_media and media_count == 0:
        return "media yo'q"
    if media_count == 0 and len(cleaned_text.strip()) < max(cfg.min_text_len, 1):
        return "matn juda qisqa"
    for w in cfg.stop_words or []:
        if w and w.lower() in low:
            return f"taqiqlangan so'z: {w}"
    req = [w for w in (cfg.required_words or []) if w]
    if req and not any(w.lower() in low for w in req):
        return "majburiy so'z topilmadi"
    return None

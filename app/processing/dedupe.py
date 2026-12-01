"""Dublikat aniqlash: normallashtirilgan matn hash + rasm perceptual hash (pHash)."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

_NORM = re.compile(r"[^\w]+", re.UNICODE)


def text_hash(cleaned_text: str) -> str | None:
    norm = _NORM.sub(" ", (cleaned_text or "").lower()).strip()
    if len(norm) < 20:  # juda qisqa matn bo'yicha dublikat demaymiz
        return None
    return hashlib.sha1(norm.encode()).hexdigest()


def image_phash(path: str | Path) -> str | None:
    try:
        import imagehash
        from PIL import Image

        with Image.open(path) as im:
            return str(imagehash.phash(im))
    except Exception:
        return None


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def phash_match(new: list[str], existing: list[str], max_distance: int) -> bool:
    for a in new:
        for b in existing:
            if a and b and len(a) == len(b) and hamming(a, b) <= max_distance:
                return True
    return False

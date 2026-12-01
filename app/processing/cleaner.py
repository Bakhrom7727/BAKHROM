"""Manba post matnini tozalash: begona telefonlar, @username, linklar, reklama qatorlari, hashtaglar."""
from __future__ import annotations

import re

# O'zbekiston operator / shahar kodlari (2 xonali)
_CODES = r"(?:20|33|50|55|61|62|65|66|67|69|70|71|72|73|74|75|76|77|78|79|87|88|90|91|93|94|95|97|98|99)"
_SEP = r"[\s\-\.]?"
_CURRENCY_AFTER = r"(?!\s*(?:so['ʻ’`‘]?m|sum|сум|\$|у\.?е|y\.?e|ming|минг|mln|млн|млрд|mlrd|usd|dollar))"

PHONE_RE = re.compile(
    rf"(?<![\d\w])(?:\+?\s?998{_SEP})?\(?{_CODES}\)?{_SEP}\d{{3}}{_SEP}\d{{2}}{_SEP}\d{{2}}(?!\d){_CURRENCY_AFTER}",
    re.IGNORECASE,
)
USERNAME_RE = re.compile(r"(?<![\w.])@[A-Za-z][A-Za-z0-9_]{3,}")
LINK_RE = re.compile(r"(?:https?://\S+|(?:www\.)?(?:t|telegram)\.me/\S+|tg://\S+)", re.IGNORECASE)
HASHTAG_RE = re.compile(r"#[\w\-]+", re.UNICODE)

# Butun qatorni o'chiradigan reklama/obuna iboralari
AD_LINE_RE = re.compile(
    r"(obuna\s*bo['ʻ’`‘]?l|kanalimiz|kanalga\s*(?:a['ʻ’`‘]?zo|qo['ʻ’`‘]?shil|o['ʻ’`‘]?t)|"
    r"подпиш|наш\s*канал|присоединяй|reklama\s*uchun|реклама|admin\s*:|админ\s*:|"
    r"e['ʻ’`‘]?lon\s*berish\s*uchun|e['ʻ’`‘]?lon\s*joylash|boshqa\s*e['ʻ’`‘]?lonlar)",
    re.IGNORECASE,
)

# Telefon olib tashlangach qolib ketadigan bo'sh "Tel:" kabi qatorlar
CONTACT_LABEL_RE = re.compile(
    r"^(?:tel|telefon|тел|телефон|aloqa|алоқа|связь|контакт|kontakt|murojaat(?:\s*uchun)?|"
    r"мурожаат(?:\s*учун)?|nomer|номер|raqam|for\s*contact|admin|админ|manzil\s*:?$)?$",
    re.IGNORECASE,
)
_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)


def extract_phones(text: str) -> list[str]:
    """Matndagi telefonlarni faqat raqamlar ko'rinishida (oxirgi 9 raqam) qaytaradi."""
    out = []
    for m in PHONE_RE.finditer(text or ""):
        digits = re.sub(r"\D", "", m.group(0))[-9:]
        if digits not in out:
            out.append(digits)
    return out


def _compile_extra(patterns: list[str]) -> list[re.Pattern]:
    res = []
    for p in patterns or []:
        try:
            res.append(re.compile(p, re.IGNORECASE))
        except re.error:
            res.append(re.compile(re.escape(p), re.IGNORECASE))
    return res


def clean_text(text: str, extra_patterns: list[str] | None = None, strip_hashtags: bool = True) -> str:
    if not text:
        return ""
    extra = _compile_extra(extra_patterns or [])
    lines_out: list[str] = []
    for raw in text.splitlines():
        line = raw
        if AD_LINE_RE.search(line):
            continue
        for rx in extra:
            line = rx.sub("", line)
        line = LINK_RE.sub("", line)
        line = USERNAME_RE.sub("", line)
        had_phone = bool(PHONE_RE.search(line))
        line = PHONE_RE.sub("", line)
        if strip_hashtags:
            line = HASHTAG_RE.sub("", line)
        line = re.sub(r"[ \t]{2,}", " ", line).strip()
        # Faqat yorliq/emoji/belgilardan iborat qolgan qatorni tashlaymiz
        core = _NON_WORD.sub(" ", line).strip()
        if not core:
            if line == "" and raw.strip() == "":
                lines_out.append("")  # asl bo'sh qator (paragraf) saqlanadi
            continue
        if (had_phone or raw != line) and CONTACT_LABEL_RE.match(core.replace(" ", "")):
            continue
        lines_out.append(line)

    result = "\n".join(lines_out)
    result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result

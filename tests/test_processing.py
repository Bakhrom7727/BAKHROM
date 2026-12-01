from datetime import datetime

from app.processing.cleaner import clean_text, extract_phones
from app.processing.dedupe import hamming, phash_match, text_hash
from app.processing.filters import FilterConfig, check
from app.processing.template import render, validate_template
from app.publisher import in_quiet_hours

SRC = """🏠 Sotiladi 3 xonali kvartira
📍 Farg'ona sh, Mustaqillik
💰 Narxi: 45 000 $
Narx 450000000 so'm
📞 Tel: +998 90 123-45-67
☎️ 91 234 56 78
(93) 555 66 77 Aziz aka
Murojaat uchun: @uyjoy_admin
👉 Kanalimizga obuna bo'ling: https://t.me/fargona_uy
#uyjoy #fargona"""


def test_clean_removes_foreign_contacts_and_ads():
    out = clean_text(SRC)
    assert "123-45-67" not in out and "234 56 78" not in out and "555 66 77" not in out
    assert "@uyjoy_admin" not in out and "t.me" not in out and "#uyjoy" not in out
    assert "obuna" not in out.lower()
    assert "Tel" not in out and "Murojaat" not in out
    # narxlar saqlanadi
    assert "45 000 $" in out and "450000000 so'm" in out
    assert "Aziz aka" in out


def test_extract_phones():
    assert extract_phones(SRC) == ["901234567", "912345678", "935556677"]


def test_extra_patterns():
    assert clean_text("Uy sotiladi\nVodiy Bozor tavsiya qiladi", ["vodiy bozor.*"]) == "Uy sotiladi"


def test_template_drops_empty_lines_and_escapes():
    tpl = "{text}\n\n📞 {phone}\n{footer}"
    out = render(tpl, text="Uy <arzon>", phone=None, footer='<a href="https://t.me/x">Kanal</a>')
    assert "📞" not in out
    assert "Uy &lt;arzon&gt;" in out
    assert '<a href="https://t.me/x">Kanal</a>' in out


def test_template_truncates_caption():
    out = render("{text}\n📞 {phone}", text="so'z " * 500, phone="+998901112233")
    assert len(out) <= 1024 and out.endswith("+998901112233") and "…" in out


def test_validate_template():
    assert validate_template("{text} {phone}") is None
    assert "majburiy" in validate_template("{phone}") or "shart" in validate_template("{phone}")
    assert "Noma'lum" in validate_template("{text} {narx}")


def test_filters():
    cfg = FilterConfig(require_media=True, stop_words=["ijara"], required_words=[])
    assert check(cfg, "uy", "uy", 0) == "media yo'q"
    assert check(cfg, "Uy IJARAGA", "x", 1).startswith("taqiqlangan")
    assert check(FilterConfig(required_words=["sotiladi"]), "uy beriladi", "uy beriladi", 1) == "majburiy so'z topilmadi"
    assert check(FilterConfig(min_text_len=15), "ok", "ok", 0) == "matn juda qisqa"
    assert check(FilterConfig(), "", "", 2) is None


def test_text_hash_normalizes():
    a = text_hash("Sotiladi 3 xonali kvartira, Farg'ona!")
    b = text_hash("sotiladi   3 xonali kvartira farg ona")
    assert a == b and text_hash("qisqa") is None


def test_phash():
    assert hamming("ff00", "ff01") == 1
    assert phash_match(["ffffffff00000000"], ["ffffffff00000001"], 6)
    assert not phash_match(["ffffffff00000000"], ["00000000ffffffff"], 6)


def test_quiet_hours():
    assert in_quiet_hours(datetime(2026, 1, 1, 3), 0, 7)
    assert not in_quiet_hours(datetime(2026, 1, 1, 8), 0, 7)
    assert in_quiet_hours(datetime(2026, 1, 1, 23), 22, 6)
    assert not in_quiet_hours(datetime(2026, 1, 1, 3), None, None)

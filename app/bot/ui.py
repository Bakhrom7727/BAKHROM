"""Admin panel matnlari va klaviaturalari."""
from __future__ import annotations

import html

from aiogram.types import InlineKeyboardButton as B
from aiogram.types import InlineKeyboardMarkup

from app.models import Direction, Source


def kb(rows: list[list[B]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


BACK_MAIN = [B(text="◀️ Orqaga", callback_data="main")]


def back_dir(did: int) -> list[B]:
    return [B(text="◀️ Orqaga", callback_data=f"d:{did}")]


def cancel_kb(did: int | None = None) -> InlineKeyboardMarkup:
    return kb([[B(text="✖️ Bekor qilish", callback_data=f"d:{did}" if did else "main")]])


def main_text(autopost: bool, queued: int, pending: int) -> str:
    return (
        "🤖 <b>Avto Posting — boshqaruv paneli</b>\n\n"
        f"⚡ Avtomatik nashr: <b>{'YONIQ' if autopost else 'OʻCHIQ'}</b>\n"
        f"🕒 Navbatda: {queued} ta\n"
        f"📝 Tasdiq kutmoqda: {pending} ta\n\n"
        "Yo'nalishni tanlang:"
    )


def main_kb(directions: list[Direction], autopost: bool, pending: int) -> InlineKeyboardMarkup:
    rows = []
    row: list[B] = []
    for d in directions:
        mark = "" if d.enabled else " 🔴"
        row.append(B(text=f"{d.title}{mark}", callback_data=f"d:{d.id}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([B(text="➕ Yangi yo'nalish", callback_data="dir:new")])
    rows.append([B(text=f"⚡ Avtomatik nashr: {'YONIQ' if autopost else 'OʻCHIQ'}", callback_data="autopost")])
    rows.append([B(text="📡 Manba kanallar holati", callback_data="status"), B(text="📊 Statistika", callback_data="stats")])
    if pending:
        rows.append([B(text=f"📝 Tasdiq kutayotganlar ({pending})", callback_data="review:list")])
    return kb(rows)


def direction_text(d: Direction, n_sources: int, queued: int) -> str:
    target = (
        f"{html.escape(d.target_title or '')} (ID: <code>{d.target_chat_id}</code>)" if d.target_chat_id else "❌ belgilanmagan"
    )
    quiet = f"{d.quiet_start:02d}:00–{d.quiet_end:02d}:00" if d.quiet_start is not None and d.quiet_start != d.quiet_end else "yo'q"
    return (
        f"<b>{html.escape(d.title)}</b>\n"
        "──────────────\n"
        f"📥 Manba kanallar: {n_sources} ta\n"
        f"📤 Bizning kanal: {target}\n"
        f"📞 Telefon: {html.escape(d.phone) if d.phone else '❌ kiritilmagan'}\n"
        f"📎 Footer: {d.footer or '❌ kiritilmagan'}\n"
        f"⚙️ Rejim: {'✅ Tasdiqlash bilan' if d.mode == 'review' else '⚡ Avto'} · "
        f"interval {d.interval_minutes} daq · tanaffus {quiet}"
        + (f" · kuniga ≤{d.daily_limit}" if d.daily_limit else "")
        + "\n"
        f"🕒 Navbatda: {queued} ta\n"
        f"{'🟢 Yoqilgan' if d.enabled else '🔴 Oʻchirilgan'}\n\n"
        "ℹ️ E'lon matni manbadan olinadi, begona telefon/link/reklama tozalanadi va shablon bo'yicha joylanadi."
    )


def direction_kb(d: Direction) -> InlineKeyboardMarkup:
    i = d.id
    return kb(
        [
            [B(text="📥 Manba kanallar", callback_data=f"d:{i}:src"), B(text="📤 Bizning kanal", callback_data=f"d:{i}:target")],
            [B(text="📞 Telefon raqam", callback_data=f"d:{i}:phone"), B(text="📎 Footer", callback_data=f"d:{i}:footer")],
            [B(text="📝 Shablon", callback_data=f"d:{i}:tpl"), B(text="👁 Namuna", callback_data=f"d:{i}:preview")],
            [B(text="⚙️ Nashr sozlamalari", callback_data=f"d:{i}:pub"), B(text="🚫 Filtrlar", callback_data=f"d:{i}:flt")],
            [
                B(text="🔴 Oʻchirish" if d.enabled else "🟢 Yoqish", callback_data=f"d:{i}:toggle"),
                B(text="🗑 Yo'nalishni o'chirish", callback_data=f"d:{i}:del"),
            ],
            BACK_MAIN,
        ]
    )


def sources_text(d: Direction, sources: list[Source]) -> str:
    lines = [f"📥 <b>{html.escape(d.title)} — manba kanallar</b>", ""]
    lines += [f"• {html.escape(s.label)}" for s in sources] or ["(hali yo'q)"]
    lines += ["", "➕ <b>Kanal qo'shish</b> tugmasini bosing yoki link yuboring."]
    return "\n".join(lines)


def sources_kb(d: Direction, sources: list[Source]) -> InlineKeyboardMarkup:
    rows = [[B(text=f"❌ {s.username or s.title or s.chat_id}", callback_data=f"src:del:{s.id}")] for s in sources]
    rows.append([B(text="➕ Kanal qo'shish", callback_data=f"d:{d.id}:src:add")])
    rows.append(back_dir(d.id))
    return kb(rows)


def publish_text(d: Direction) -> str:
    quiet = f"{d.quiet_start}–{d.quiet_end}" if d.quiet_start is not None and d.quiet_start != d.quiet_end else "yo'q"
    return (
        f"⚙️ <b>{html.escape(d.title)} — nashr sozlamalari</b>\n\n"
        f"Rejim: <b>{'Tasdiqlash bilan' if d.mode == 'review' else 'Avto'}</b>\n"
        "  • Avto — post navbatga tushadi va avtomatik chiqadi\n"
        "  • Tasdiqlash — har post sizga keladi, ✅ bosganingizdan keyin chiqadi\n"
        f"Postlar oralig'i: <b>{d.interval_minutes} daqiqa</b> (0 = darhol)\n"
        f"Tungi tanaffus (soat): <b>{quiet}</b>\n"
        f"Kunlik limit: <b>{d.daily_limit or 'cheksiz'}</b>"
    )


def publish_kb(d: Direction) -> InlineKeyboardMarkup:
    i = d.id
    return kb(
        [
            [B(text=f"Rejim: {'✅ Tasdiqlash' if d.mode == 'review' else '⚡ Avto'}", callback_data=f"d:{i}:mode")],
            [B(text="⏱ Interval", callback_data=f"d:{i}:interval"), B(text="🌙 Tanaffus", callback_data=f"d:{i}:quiet")],
            [B(text="📈 Kunlik limit", callback_data=f"d:{i}:limit")],
            back_dir(i),
        ]
    )


def _words(ws: list[str]) -> str:
    return html.escape(", ".join(ws)) if ws else "—"


def filters_text(d: Direction) -> str:
    return (
        f"🚫 <b>{html.escape(d.title)} — filtrlar</b>\n\n"
        f"Media majburiy: <b>{'ha' if d.require_media else 'yoʻq'}</b>\n"
        f"Taqiqlangan so'zlar: {_words(d.stop_words)}\n"
        f"Majburiy so'zlar (kamida bittasi): {_words(d.required_words)}\n"
        f"Qo'shimcha tozalash: {_words(d.cleanup_patterns)}\n\n"
        "Begona telefonlar, @username, linklar, hashtag va «obuna bo'ling» qatorlari doim avtomatik tozalanadi."
    )


def filters_kb(d: Direction) -> InlineKeyboardMarkup:
    i = d.id
    return kb(
        [
            [B(text=f"🖼 Media majburiy: {'ha' if d.require_media else 'yoʻq'}", callback_data=f"d:{i}:reqmedia")],
            [B(text="⛔ Taqiqlangan so'zlar", callback_data=f"d:{i}:stop")],
            [B(text="✅ Majburiy so'zlar", callback_data=f"d:{i}:req")],
            [B(text="🧹 Qo'shimcha tozalash", callback_data=f"d:{i}:clean")],
            back_dir(i),
        ]
    )


def review_kb(post_id: int) -> InlineKeyboardMarkup:
    return kb(
        [
            [B(text="⚡ Hozir joylash", callback_data=f"rv:now:{post_id}"), B(text="✅ Navbatga", callback_data=f"rv:ok:{post_id}")],
            [B(text="✏️ Matnni tahrirlash", callback_data=f"rv:edit:{post_id}"), B(text="❌ Rad etish", callback_data=f"rv:no:{post_id}")],
        ]
    )

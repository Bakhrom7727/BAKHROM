"""Admin panel handlerlari."""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from app import db, runtime, userbot
from app.bot import ui
from app.models import DEFAULT_TEMPLATE, Direction, Post, PostStatus, Source
from app.processing.cleaner import clean_text
from app.processing.template import render, validate_template

log = logging.getLogger(__name__)
router = Router(name="admin")

SAMPLE_TEXT = (
    "🏠 Sotiladi 3 xonali kvartira\n📍 Farg'ona sh., Mustaqillik ko'chasi\n💰 Narxi: 45 000 $\n"
    "📞 Tel: +998 90 123 45 67\n👉 Kanalimizga obuna bo'ling: @begona_kanal"
)


class Input(StatesGroup):
    waiting = State()


# ---------- yordamchilar ----------

async def _counts(s, did: int | None = None) -> tuple[int, int]:
    q = select(Post.status, func.count(Post.id)).where(Post.status.in_([PostStatus.QUEUED, PostStatus.PENDING_REVIEW]))
    if did:
        q = q.where(Post.direction_id == did)
    rows = dict((await s.execute(q.group_by(Post.status))).all())
    return rows.get(PostStatus.QUEUED, 0), rows.get(PostStatus.PENDING_REVIEW, 0)


async def _show(target: Message | CallbackQuery, text: str, markup) -> None:
    if isinstance(target, CallbackQuery):
        try:
            await target.message.edit_text(text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
        except Exception:
            await target.message.answer(text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
        await target.answer()
    else:
        await target.answer(text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)


async def show_main(target: Message | CallbackQuery) -> None:
    async with db.session() as s:
        dirs = (await s.execute(select(Direction).order_by(Direction.id))).scalars().all()
        queued, pending = await _counts(s)
    ap = await db.autopost_enabled()
    await _show(target, ui.main_text(ap, queued, pending), ui.main_kb(dirs, ap, pending))


async def show_direction(target: Message | CallbackQuery, did: int) -> None:
    async with db.session() as s:
        d = await s.get(Direction, did)
        if not d:
            return await show_main(target)
        n = await s.scalar(select(func.count(Source.id)).where(Source.direction_id == did))
        queued, _ = await _counts(s, did)
    await _show(target, ui.direction_text(d, n or 0, queued), ui.direction_kb(d))


async def show_sources(target, did: int) -> None:
    async with db.session() as s:
        d = await s.get(Direction, did)
        srcs = (await s.execute(select(Source).where(Source.direction_id == did).order_by(Source.id))).scalars().all()
    await _show(target, ui.sources_text(d, srcs), ui.sources_kb(d, srcs))


async def _ask(cb: CallbackQuery, state: FSMContext, did: int | None, field: str, prompt: str, **extra) -> None:
    await state.set_state(Input.waiting)
    await state.update_data(did=did, field=field, **extra)
    await cb.message.answer(prompt, parse_mode="HTML", reply_markup=ui.cancel_kb(did), disable_web_page_preview=True)
    await cb.answer()


# ---------- asosiy menyu ----------

@router.message(CommandStart())
@router.message(Command("panel"))
async def cmd_start(m: Message, state: FSMContext):
    await state.clear()
    await show_main(m)


@router.message(Command("id"))
async def cmd_id(m: Message):
    await m.answer(f"Sizning ID: <code>{m.from_user.id}</code>", parse_mode="HTML")


@router.callback_query(F.data == "main")
async def cb_main(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show_main(cb)


@router.callback_query(F.data == "autopost")
async def cb_autopost(cb: CallbackQuery):
    on = not await db.autopost_enabled()
    await db.set_setting("autopost", "1" if on else "0")
    await show_main(cb)


@router.callback_query(F.data == "status")
async def cb_status(cb: CallbackQuery):
    connected = bool(runtime.client and runtime.client.is_connected())
    lines = [f"📡 <b>Manba kanallar holati</b>\n\n{'✅' if connected else '❌'} Telethon: {'ulangan' if connected else 'uzilgan'}"]
    now = datetime.now(timezone.utc)
    ok = stale = off = 0
    async with db.session() as s:
        dirs = (await s.execute(select(Direction).order_by(Direction.id))).scalars().all()
        for d in dirs:
            srcs = (await s.execute(select(Source).where(Source.direction_id == d.id))).scalars().all()
            lines.append(f"\n<b>{html.escape(d.title)}</b> ({len(srcs)} ta)")
            for src in srcs:
                seen = src.last_seen_at
                if seen and seen.tzinfo is None:
                    seen = seen.replace(tzinfo=timezone.utc)
                if not src.enabled:
                    icon, off = "⏸", off + 1
                elif seen and now - seen > timedelta(hours=24):
                    icon, stale = "⏳", stale + 1
                else:
                    icon, ok = "✅", ok + 1
                lines.append(f"• {html.escape(src.label)} — {icon} (msg {src.last_msg_id})")
    lines.append(f"\n📊 Jami: ✅ {ok} | ⏳ {stale} (24 soatdan beri jim) | ⏸ {off}")
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:3990] + "\n…"
    await _show(cb, text, ui.kb([ui.BACK_MAIN]))


@router.callback_query(F.data == "stats")
async def cb_stats(cb: CallbackQuery):
    now = datetime.now(timezone.utc)
    names = {
        PostStatus.PUBLISHED: "✅ joylandi",
        PostStatus.QUEUED: "🕒 navbatda",
        PostStatus.PENDING_REVIEW: "📝 tasdiq kutmoqda",
        PostStatus.DUPLICATE: "♻️ dublikat",
        PostStatus.FILTERED: "🚫 filtrlandi",
        PostStatus.REJECTED: "❌ rad etildi",
        PostStatus.FAILED: "⚠️ xato",
    }
    lines = ["📊 <b>Statistika</b>"]
    async with db.session() as s:
        dirs = (await s.execute(select(Direction).order_by(Direction.id))).scalars().all()
        for label, since in (("Bugun (24 soat)", now - timedelta(days=1)), ("7 kun", now - timedelta(days=7))):
            lines.append(f"\n<b>{label}</b>")
            for d in dirs:
                rows = dict(
                    (
                        await s.execute(
                            select(Post.status, func.count(Post.id))
                            .where(Post.direction_id == d.id, Post.created_at >= since)
                            .group_by(Post.status)
                        )
                    ).all()
                )
                parts = [f"{names[k]} {v}" for k, v in rows.items() if k in names and v]
                lines.append(f"{html.escape(d.title)}: " + (", ".join(parts) if parts else "—"))
    await _show(cb, "\n".join(lines), ui.kb([ui.BACK_MAIN]))


# ---------- yo'nalish ----------

@router.callback_query(F.data == "dir:new")
async def cb_new_dir(cb: CallbackQuery, state: FSMContext):
    await _ask(cb, state, None, "new_dir", "Yangi yo'nalish emoji va nomini yuboring.\nMasalan: <code>💼 Ish e'lonlari</code>")


@router.callback_query(F.data.regexp(r"^d:(\d+)$"))
async def cb_dir(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show_direction(cb, int(cb.data.split(":")[1]))


@router.callback_query(F.data.regexp(r"^d:(\d+):(\w+)(?::(\w+))?$"))
async def cb_dir_action(cb: CallbackQuery, state: FSMContext, bot: Bot):
    parts = cb.data.split(":")
    did, action = int(parts[1]), parts[2]
    sub = parts[3] if len(parts) > 3 else None
    async with db.session() as s:
        d = await s.get(Direction, did)
        if not d:
            return await show_main(cb)

        if action == "src" and sub == "add":
            return await _ask(
                cb, state, did, "src_add",
                "Manba kanal linki yoki @username yuboring (bir nechtasini har qatorda).\n"
                "Yopiq kanal uchun taklif linki: <code>https://t.me/+xxxx</code>\n"
                "Userbot kanalga avtomatik qo'shiladi.",
            )
        if action == "src":
            return await show_sources(cb, did)
        if action == "target":
            return await _ask(
                cb, state, did, "target",
                "Bizning kanalni yuboring: <code>@username</code>, <code>-100…</code> ID yoki kanaldan istalgan xabarni forward qiling.\n\n"
                "⚠️ Bot kanalga <b>admin</b> qilingan va «Xabar joylash» huquqi berilgan bo'lishi kerak.",
            )
        if action == "phone":
            return await _ask(cb, state, did, "phone", f"Telefon raqamni yuboring (o'chirish uchun <code>-</code>).\nHozirgi: {html.escape(d.phone or '—')}")
        if action == "footer":
            return await _ask(
                cb, state, did, "footer",
                "Footer matnini yuboring. Qalin, link va boshqa formatlash saqlanadi (o'chirish uchun <code>-</code>).\n"
                f"Hozirgi: {d.footer or '—'}",
            )
        if action == "tpl":
            return await _ask(
                cb, state, did, "tpl",
                "📝 <b>Shablon</b>\n\nO'zgaruvchilar:\n<code>{text}</code> — tozalangan e'lon matni (majburiy)\n"
                "<code>{phone}</code> — telefon\n<code>{footer}</code> — footer\n<code>{direction}</code> — yo'nalish nomi\n"
                "<code>{date}</code> — sana\n\nQiymat bo'sh bo'lsa, o'sha qator chiqmaydi. Formatlash (qalin, kursiv, link) saqlanadi.\n\n"
                f"Hozirgi shablon:\n<pre>{html.escape(d.template)}</pre>\n\nYangi shablonni yuboring (standartga qaytarish: <code>-</code>)",
            )
        if action == "preview":
            text = render(
                d.template, text=clean_text(SAMPLE_TEXT, d.cleanup_patterns), phone=d.phone, footer=d.footer,
                direction=d.name, date=datetime.now().strftime("%d.%m.%Y"), has_media=False,
            )
            await cb.message.answer(
                "👁 <b>Namuna</b> — manbadagi matn:\n<pre>" + html.escape(SAMPLE_TEXT) + "</pre>\nKanalda shunday chiqadi ⬇️",
                parse_mode="HTML",
            )
            await cb.message.answer(text, parse_mode="HTML", disable_web_page_preview=True, reply_markup=ui.kb([ui.back_dir(did)]))
            return await cb.answer()
        if action == "pub":
            return await _show(cb, ui.publish_text(d), ui.publish_kb(d))
        if action == "mode":
            d.mode = "auto" if d.mode == "review" else "review"
            await s.commit()
            return await _show(cb, ui.publish_text(d), ui.publish_kb(d))
        if action == "interval":
            return await _ask(cb, state, did, "interval", "Postlar orasidagi daqiqani yuboring (0 = darhol). Masalan: <code>10</code>")
        if action == "quiet":
            return await _ask(cb, state, did, "quiet", "Tungi tanaffus soatlarini yuboring, masalan <code>0-7</code> (00:00–07:00 post chiqmaydi). O'chirish: <code>-</code>")
        if action == "limit":
            return await _ask(cb, state, did, "limit", "Kunlik maksimal postlar sonini yuboring (0 = cheksiz)")
        if action == "flt":
            return await _show(cb, ui.filters_text(d), ui.filters_kb(d))
        if action == "reqmedia":
            d.require_media = not d.require_media
            await s.commit()
            return await _show(cb, ui.filters_text(d), ui.filters_kb(d))
        if action in ("stop", "req"):
            title = "Taqiqlangan" if action == "stop" else "Majburiy"
            return await _ask(cb, state, did, action, f"{title} so'zlarni vergul bilan yuboring. Tozalash: <code>-</code>")
        if action == "clean":
            return await _ask(
                cb, state, did, "clean",
                "Matndan qo'shimcha o'chiriladigan iboralarni har qatorda yuboring (regex ham bo'ladi). Tozalash: <code>-</code>",
            )
        if action == "toggle":
            d.enabled = not d.enabled
            await s.commit()
            return await show_direction(cb, did)
        if action == "del":
            if sub == "yes":
                await s.delete(d)
                await s.commit()
                await userbot.refresh_watched()
                return await show_main(cb)
            return await _show(
                cb, f"🗑 <b>{html.escape(d.title)}</b> yo'nalishi va uning barcha sozlamalari o'chirilsinmi?",
                ui.kb([[ui.B(text="✅ Ha, o'chirish", callback_data=f"d:{did}:del:yes")], ui.back_dir(did)]),
            )
    await cb.answer()


@router.callback_query(F.data.regexp(r"^src:del:(\d+)$"))
async def cb_src_del(cb: CallbackQuery):
    sid = int(cb.data.split(":")[2])
    async with db.session() as s:
        src = await s.get(Source, sid)
        if not src:
            return await cb.answer("Topilmadi")
        did = src.direction_id
        await s.delete(src)
        await s.commit()
    await userbot.refresh_watched()
    await show_sources(cb, did)


# ---------- matn kiritish ----------

def _clear_value(text: str) -> bool:
    return text.strip() in ("-", "—")


@router.message(Input.waiting)
async def on_input(m: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    did, field = data.get("did"), data.get("field")
    raw = m.text or m.caption or ""

    if field == "rv_edit":
        from app.bot.review import apply_edit

        await state.clear()
        return await apply_edit(m, data["post_id"], m.html_text or raw)

    if field == "new_dir":
        parts = raw.strip().split(maxsplit=1)
        if len(parts) == 2 and not re.match(r"\w", parts[0]):
            emoji, name = parts
        else:
            emoji, name = "📢", raw.strip()
        if not name:
            return await m.answer("Nom bo'sh bo'lmasin")
        async with db.session() as s:
            if await s.scalar(select(Direction.id).where(Direction.name == name)):
                return await m.answer("Bunday nomli yo'nalish bor")
            d = Direction(name=name[:64], emoji=emoji[:8], template=DEFAULT_TEMPLATE)
            s.add(d)
            await s.commit()
            new_id = d.id
        await state.clear()
        return await show_direction(m, new_id)

    async with db.session() as s:
        d = await s.get(Direction, did)
        if not d:
            await state.clear()
            return await show_main(m)

        if field == "src_add":
            if not runtime.client:
                return await m.answer("Userbot ulanmagan")
            added, errors = [], []
            for line in [x for x in re.split(r"[\s,]+", raw) if x]:
                try:
                    chat_id, username, title, last_id = await userbot.resolve_and_join(runtime.client, line)
                except Exception as e:
                    errors.append(f"{html.escape(line)} — {html.escape(str(e)[:120])}")
                    continue
                if chat_id == d.target_chat_id:
                    errors.append(f"{html.escape(line)} — bu bizning kanal")
                    continue
                exists = await s.scalar(select(Source.id).where(Source.direction_id == did, Source.chat_id == chat_id))
                if exists:
                    errors.append(f"{html.escape(line)} — allaqachon bor")
                    continue
                s.add(Source(direction_id=did, chat_id=chat_id, username=username, title=title, last_msg_id=last_id))
                added.append(f"@{username}" if username else title)
            await s.commit()
            await userbot.refresh_watched()
            await state.clear()
            msg = ""
            if added:
                msg += "✅ Qo'shildi: " + ", ".join(html.escape(a) for a in added) + "\n"
            if errors:
                msg += "⚠️ Xato:\n" + "\n".join(errors)
            await m.answer(msg or "Hech narsa qo'shilmadi", parse_mode="HTML")
            return await show_sources(m, did)

        if field == "target":
            ref: str | int | None = None
            if m.forward_from_chat:
                ref = m.forward_from_chat.id
            else:
                t = raw.strip()
                mm = re.search(r"(?:t\.me/|@)([A-Za-z]\w{3,})", t)
                ref = "@" + mm.group(1) if mm else (int(t) if re.fullmatch(r"-?\d+", t) else None)
            if ref is None:
                return await m.answer("Kanalni aniqlab bo'lmadi. @username, ID yoki forward yuboring.")
            try:
                chat = await bot.get_chat(ref)
                me = await bot.get_me()
                member = await bot.get_chat_member(chat.id, me.id)
            except Exception as e:
                return await m.answer(f"❌ Kanal topilmadi yoki bot unga qo'shilmagan: {html.escape(str(e)[:150])}", parse_mode="HTML")
            if member.status not in ("administrator", "creator") or not getattr(member, "can_post_messages", True):
                return await m.answer("❌ Bot bu kanalda admin emas yoki xabar joylash huquqi yo'q. Botni admin qilib, qayta yuboring.")
            d.target_chat_id, d.target_title = chat.id, chat.title
        elif field == "phone":
            d.phone = None if _clear_value(raw) else raw.strip()[:64]
        elif field == "footer":
            d.footer = None if _clear_value(raw) else (m.html_text or raw).strip()
        elif field == "tpl":
            if _clear_value(raw):
                d.template = DEFAULT_TEMPLATE
            else:
                tpl = (m.html_text or raw).strip()
                err = validate_template(tpl)
                if err:
                    return await m.answer("❌ " + err)
                d.template = tpl
        elif field == "interval":
            if not raw.strip().isdigit():
                return await m.answer("Raqam yuboring")
            d.interval_minutes = int(raw.strip())
        elif field == "limit":
            if not raw.strip().isdigit():
                return await m.answer("Raqam yuboring")
            d.daily_limit = int(raw.strip())
        elif field == "quiet":
            if _clear_value(raw):
                d.quiet_start = d.quiet_end = None
            else:
                mm = re.fullmatch(r"\s*(\d{1,2})\s*[-–:]\s*(\d{1,2})\s*", raw)
                if not mm or int(mm.group(1)) > 23 or int(mm.group(2)) > 23:
                    return await m.answer("Format: 0-7")
                d.quiet_start, d.quiet_end = int(mm.group(1)), int(mm.group(2))
        elif field in ("stop", "req"):
            words = [] if _clear_value(raw) else [w.strip() for w in raw.split(",") if w.strip()]
            if field == "stop":
                d.stop_words = words
            else:
                d.required_words = words
        elif field == "clean":
            d.cleanup_patterns = [] if _clear_value(raw) else [x.strip() for x in raw.splitlines() if x.strip()]
        await s.commit()
    await state.clear()
    await m.answer("✅ Saqlandi")
    await show_direction(m, did)

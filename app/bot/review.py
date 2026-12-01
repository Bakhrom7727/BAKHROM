"""Moderatsiya: "Tasdiqlash bilan" rejimidagi postlar adminlarga preview bilan keladi."""
from __future__ import annotations

import html
import logging

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from app import db, runtime
from app.bot import ui
from app.bot.admin import Input
from app.config import get_settings
from app.models import Direction, Post, PostStatus
from app.pipeline import remove_post_media
from app.publisher import publish_post, send_post

log = logging.getLogger(__name__)
router = Router(name="review")


async def notify_admins(post_id: int) -> None:
    bot: Bot = runtime.bot
    async with db.session() as s:
        post = await s.get(Post, post_id)
        d = await s.get(Direction, post.direction_id)
    head = f"📝 <b>Tasdiq kutmoqda</b> · {html.escape(d.title)} · manba: {html.escape(post.source_label or '')} · #{post.id}"
    for admin in get_settings().admin_ids:
        try:
            await bot.send_message(admin, head, parse_mode="HTML")
            await send_post(bot, admin, post.final_text, post.media or [])
            await bot.send_message(admin, f"#{post.id} uchun amal tanlang:", reply_markup=ui.review_kb(post.id))
        except Exception:
            log.exception("admin %s ga preview yuborilmadi", admin)


@router.callback_query(F.data == "review:list")
async def cb_list(cb: CallbackQuery):
    async with db.session() as s:
        ids = (
            await s.execute(select(Post.id).where(Post.status == PostStatus.PENDING_REVIEW).order_by(Post.created_at).limit(10))
        ).scalars().all()
    await cb.answer()
    if not ids:
        return await cb.message.answer("Tasdiq kutayotgan post yo'q")
    for pid in ids:
        await notify_admins(pid)


@router.callback_query(F.data.regexp(r"^rv:(now|ok|no|edit):(\d+)$"))
async def cb_review(cb: CallbackQuery, state: FSMContext, bot: Bot):
    _, action, pid = cb.data.split(":")
    pid = int(pid)
    async with db.session() as s:
        post = await s.get(Post, pid)
        if not post or post.status != PostStatus.PENDING_REVIEW:
            await cb.answer("Bu post allaqachon ko'rib chiqilgan", show_alert=True)
            return await cb.message.edit_reply_markup(reply_markup=None)
        if action == "edit":
            await state.set_state(Input.waiting)
            await state.update_data(did=post.direction_id, field="rv_edit", post_id=pid)
            await cb.message.answer(
                "Yangi to'liq matnni yuboring (telefon va footer bilan birga). Joriy matn:\n\n"
                f"<pre>{html.escape(post.final_text)}</pre>",
                parse_mode="HTML",
            )
            return await cb.answer()
        if action == "no":
            post.status, post.reason = PostStatus.REJECTED, f"admin {cb.from_user.id}"
            await s.commit()
            remove_post_media(post)
            await cb.message.edit_text(f"❌ #{pid} rad etildi")
            return await cb.answer()
        post.status = PostStatus.QUEUED
        await s.commit()
    if action == "now":
        ok = await publish_post(bot, pid)
        await cb.message.edit_text(f"⚡ #{pid} joylandi" if ok else f"⚠️ #{pid} joylanmadi (kanal belgilanmaganmi?)")
    else:
        await cb.message.edit_text(f"✅ #{pid} navbatga qo'shildi")
    await cb.answer()


async def apply_edit(m: Message, post_id: int, new_text: str) -> None:
    async with db.session() as s:
        post = await s.get(Post, post_id)
        if not post or post.status != PostStatus.PENDING_REVIEW:
            await m.answer("Post topilmadi yoki allaqachon ko'rib chiqilgan")
            return
        limit = 1024 if post.media else 4096
        post.final_text = new_text[:limit]
        await s.commit()
    await m.answer("✏️ Matn yangilandi. Qayta ko'rib chiqing:")
    await send_post(m.bot, m.chat.id, post.final_text, post.media or [])
    await m.answer(f"#{post_id} uchun amal tanlang:", reply_markup=ui.review_kb(post_id))

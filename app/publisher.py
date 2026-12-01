"""Navbatdagi postlarni yo'nalish sozlamalari (interval, tungi tanaffus, kunlik limit) bo'yicha kanalga joylaydi."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import FSInputFile, InputMediaAnimation, InputMediaPhoto, InputMediaVideo, LinkPreviewOptions
from sqlalchemy import func, select

from app import db, runtime
from app.config import get_settings
from app.models import Direction, Post, PostStatus
from app.pipeline import remove_post_media

log = logging.getLogger(__name__)
NO_PREVIEW = LinkPreviewOptions(is_disabled=True)


def in_quiet_hours(now_local: datetime, start: int | None, end: int | None) -> bool:
    if start is None or end is None or start == end:
        return False
    h = now_local.hour
    return start <= h < end if start < end else (h >= start or h < end)


async def send_post(bot: Bot, chat_id: int, text: str, media: list[dict], reply_markup=None) -> list[int]:
    """Postni chatga yuboradi (kanal yoki admin preview). Yuborilgan message id lar."""
    settings = get_settings()
    limit = settings.bot_upload_limit_mb * 1024 * 1024
    if any(m.get("size", 0) > limit for m in media) and runtime.client is not None:
        # Katta fayllar: userbot orqali (userbot target kanalda admin bo'lishi kerak)
        files = [m["path"] for m in media]
        res = await runtime.client.send_file(chat_id, files, caption=text, parse_mode="html")
        res = res if isinstance(res, list) else [res]
        return [r.id for r in res]

    if not media:
        m = await bot.send_message(chat_id, text, parse_mode="HTML", link_preview_options=NO_PREVIEW, reply_markup=reply_markup)
        return [m.message_id]
    if len(media) == 1:
        item = media[0]
        f = FSInputFile(item["path"])
        kw = dict(caption=text or None, parse_mode="HTML", reply_markup=reply_markup)
        if item["type"] == "photo":
            m = await bot.send_photo(chat_id, f, **kw)
        elif item["type"] == "video":
            m = await bot.send_video(chat_id, f, supports_streaming=True, **kw)
        elif item["type"] == "animation":
            m = await bot.send_animation(chat_id, f, **kw)
        else:
            m = await bot.send_document(chat_id, f, **kw)
        return [m.message_id]

    group = []
    for i, item in enumerate(media[:10]):
        cls = {"photo": InputMediaPhoto, "video": InputMediaVideo}.get(item["type"], InputMediaAnimation)
        if cls is InputMediaAnimation:
            continue  # albomda animatsiya qo'llanmaydi
        kw = {"caption": text, "parse_mode": "HTML"} if not group else {}
        group.append(cls(media=FSInputFile(item["path"]), **kw))
    if not group:
        return await send_post(bot, chat_id, text, media[:1], reply_markup)
    msgs = await bot.send_media_group(chat_id, group)
    return [m.message_id for m in msgs]


async def publish_post(bot: Bot, post_id: int) -> bool:
    async with db.session() as s:
        post = await s.get(Post, post_id)
        if not post or post.status not in (PostStatus.QUEUED, PostStatus.PENDING_REVIEW):
            return False
        d = await s.get(Direction, post.direction_id)
        if not d or not d.target_chat_id:
            post.reason = "target kanal belgilanmagan"
            await s.commit()
            return False
        try:
            ids = await send_post(bot, d.target_chat_id, post.final_text, post.media or [])
        except TelegramRetryAfter:
            raise
        except Exception as e:
            log.exception("publish xato %s", post_id)
            post.status, post.reason = PostStatus.FAILED, str(e)[:500]
            await s.commit()
            remove_post_media(post)
            return False
        now = datetime.now(timezone.utc)
        post.status, post.published_at, post.target_msg_ids = PostStatus.PUBLISHED, now, ids
        d.last_published_at = now
        await s.commit()
        remove_post_media(post)
        log.info("published %s -> %s", post_id, d.target_chat_id)
        return True


async def _tick(bot: Bot) -> None:
    if not await db.autopost_enabled():
        return
    settings = get_settings()
    tz = ZoneInfo(settings.timezone)
    now = datetime.now(timezone.utc)
    now_local = now.astimezone(tz)
    day_start = now_local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)

    async with db.session() as s:
        directions = (
            await s.execute(select(Direction).where(Direction.enabled.is_(True), Direction.target_chat_id.is_not(None)))
        ).scalars().all()
        jobs = []
        for d in directions:
            if in_quiet_hours(now_local, d.quiet_start, d.quiet_end):
                continue
            last = d.last_published_at
            if last and last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            if last and now - last < timedelta(minutes=d.interval_minutes):
                continue
            if d.daily_limit:
                cnt = await s.scalar(
                    select(func.count(Post.id)).where(
                        Post.direction_id == d.id, Post.status == PostStatus.PUBLISHED, Post.published_at >= day_start
                    )
                )
                if cnt >= d.daily_limit:
                    continue
            pid = await s.scalar(
                select(Post.id)
                .where(Post.direction_id == d.id, Post.status == PostStatus.QUEUED)
                .order_by(Post.created_at)
                .limit(1)
            )
            if pid:
                jobs.append(pid)
    for pid in jobs:
        await publish_post(bot, pid)


async def run_publisher(bot: Bot) -> None:
    settings = get_settings()
    while True:
        try:
            await _tick(bot)
        except TelegramRetryAfter as e:
            log.warning("flood limit, %s s kutamiz", e.retry_after)
            await asyncio.sleep(e.retry_after + 1)
        except Exception:
            log.exception("publisher tick xato")
        await asyncio.sleep(settings.publish_tick_seconds)

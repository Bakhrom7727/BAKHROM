"""Manbadan kelgan xabar(lar)ni qayta ishlash: tozalash -> filtr -> dublikat -> shablon -> navbat/moderatsiya."""
from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Awaitable, Callable
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app import db
from app.config import get_settings
from app.models import Direction, Post, PostStatus, Source
from app.processing import dedupe, filters
from app.processing.cleaner import clean_text
from app.processing.template import render

log = logging.getLogger(__name__)

MAX_MEDIA_BYTES = 200 * 1024 * 1024
ACTIVE_STATUSES = (PostStatus.QUEUED, PostStatus.PENDING_REVIEW, PostStatus.PUBLISHED)


@dataclass
class MediaItem:
    """Yuklab olinadigan media. `download` -> fayl yo'li (yoki None)."""

    kind: str  # photo | video | document | animation
    size: int
    download: Callable[[Path], Awaitable[str | None]]


@dataclass
class Incoming:
    chat_id: int
    msg_id: int  # albomda eng katta id
    text: str
    media: list[MediaItem] = field(default_factory=list)


# Review rejimidagi post yaratilganda chaqiriladi (bot/review.py o'rnatadi)
on_review_needed: Callable[[int], Awaitable[None]] | None = None


def _local_date(settings) -> str:
    return datetime.now(ZoneInfo(settings.timezone)).strftime("%d.%m.%Y")


async def _is_duplicate(s, direction_id: int, thash: str | None, phashes: list[str], settings) -> bool:
    since = datetime.now(timezone.utc) - timedelta(days=settings.dedupe_days)
    base = select(Post).where(
        Post.direction_id == direction_id, Post.created_at >= since, Post.status.in_(ACTIVE_STATUSES)
    )
    if thash:
        hit = (await s.execute(base.where(Post.text_hash == thash).limit(1))).scalar_one_or_none()
        if hit:
            return True
    if phashes:
        rows = (await s.execute(base.with_only_columns(Post.phashes))).scalars().all()
        for existing in rows:
            if existing and dedupe.phash_match(phashes, existing, settings.phash_max_distance):
                return True
    return False


def _link_or_copy(src: str, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return str(dst)


async def process(incoming: Incoming) -> list[int]:
    """Xabarni barcha mos yo'nalishlar bo'yicha qayta ishlaydi. Yaratilgan post id larini qaytaradi."""
    settings = get_settings()
    created: list[int] = []
    downloaded: list[dict] | None = None  # bir marta yuklab olinadi
    phashes: list[str] = []
    tmp_dir = settings.media_dir / "_tmp" / f"{abs(incoming.chat_id)}_{incoming.msg_id}"

    async with db.session() as s:
        sources = (
            await s.execute(
                select(Source)
                .options(selectinload(Source.direction))
                .where(Source.chat_id == incoming.chat_id, Source.enabled.is_(True))
            )
        ).scalars().all()

        for src in sources:
            d: Direction = src.direction
            if incoming.msg_id <= (src.last_msg_id or 0):
                continue
            src.last_msg_id = incoming.msg_id
            src.last_seen_at = datetime.now(timezone.utc)
            if not d.enabled:
                continue
            exists = await s.scalar(
                select(Post.id).where(
                    Post.direction_id == d.id,
                    Post.source_chat_id == incoming.chat_id,
                    Post.source_msg_id == incoming.msg_id,
                )
            )
            if exists:
                continue

            post = Post(
                direction_id=d.id,
                source_chat_id=incoming.chat_id,
                source_msg_id=incoming.msg_id,
                source_label=src.label,
                original_text=incoming.text or "",
            )
            cleaned = clean_text(incoming.text, d.cleanup_patterns)
            media_count = len(incoming.media)

            reason = filters.check(
                filters.FilterConfig(d.require_media, d.min_text_len, d.stop_words, d.required_words),
                incoming.text,
                cleaned,
                media_count,
            )
            thash = dedupe.text_hash(cleaned)
            post.text_hash = thash
            if reason:
                post.status, post.reason = PostStatus.FILTERED, reason
            elif await _is_duplicate(s, d.id, thash, [], settings):
                post.status, post.reason = PostStatus.DUPLICATE, "matn bir xil"
            else:
                if media_count and downloaded is None:
                    downloaded = []
                    for i, m in enumerate(incoming.media):
                        if m.size and m.size > MAX_MEDIA_BYTES:
                            continue
                        path = await m.download(tmp_dir / str(i))
                        if path:
                            downloaded.append({"type": m.kind, "path": path, "size": os.path.getsize(path)})
                            if m.kind == "photo":
                                ph = dedupe.image_phash(path)
                                if ph:
                                    phashes.append(ph)
                post.phashes = phashes
                if phashes and await _is_duplicate(s, d.id, None, phashes, settings):
                    post.status, post.reason = PostStatus.DUPLICATE, "rasm bir xil"
                elif d.require_media and not downloaded:
                    post.status, post.reason = PostStatus.FILTERED, "media yuklanmadi"
                else:
                    post.final_text = render(
                        d.template,
                        text=cleaned,
                        phone=d.phone,
                        footer=d.footer,
                        direction=d.name,
                        source=src.label,
                        date=_local_date(settings),
                        has_media=bool(downloaded),
                    )
                    post.status = PostStatus.PENDING_REVIEW if d.mode == "review" else PostStatus.QUEUED

            s.add(post)
            await s.flush()

            if post.status in (PostStatus.QUEUED, PostStatus.PENDING_REVIEW) and downloaded:
                post_dir = settings.media_dir / str(post.id)
                post.media = [
                    {**m, "path": _link_or_copy(m["path"], post_dir / Path(m["path"]).name)} for m in downloaded
                ]
            created.append(post.id)
            log.info("post %s [%s] %s: %s", post.id, d.name, src.label, post.status)

        await s.commit()

    shutil.rmtree(tmp_dir, ignore_errors=True)

    if on_review_needed:
        async with db.session() as s:
            for pid in created:
                p = await s.get(Post, pid)
                if p and p.status == PostStatus.PENDING_REVIEW:
                    try:
                        await on_review_needed(pid)
                    except Exception:
                        log.exception("review notify failed for %s", pid)
    return created


def remove_post_media(post: Post) -> None:
    settings = get_settings()
    shutil.rmtree(settings.media_dir / str(post.id), ignore_errors=True)

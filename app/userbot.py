"""Telethon userbot: manba kanallarni kuzatadi (ochiq va yopiq), kanal qo'shish/qo'shilish."""
from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from sqlalchemy import select
from telethon import TelegramClient, events, utils
from telethon.errors import FloodWaitError, UserAlreadyParticipantError
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.messages import CheckChatInviteRequest, ImportChatInviteRequest
from telethon.tl.types import (
    ChatInviteAlready,
    DocumentAttributeAnimated,
    DocumentAttributeVideo,
    Message,
    MessageMediaDocument,
    MessageMediaPhoto,
)

from app import db
from app.config import get_settings
from app.models import Source
from app.pipeline import Incoming, MediaItem, process

log = logging.getLogger(__name__)

_watched: set[int] = set()


async def refresh_watched() -> None:
    """Kuzatiladigan chat id lar keshini DB dan yangilaydi."""
    async with db.session() as s:
        ids = (await s.execute(select(Source.chat_id).where(Source.enabled.is_(True)))).scalars().all()
    _watched.clear()
    _watched.update(ids)
    log.info("kuzatilmoqda: %d kanal", len(_watched))


def _media_item(msg: Message) -> MediaItem | None:
    media = msg.media
    if isinstance(media, MessageMediaPhoto) and media.photo:
        kind, size = "photo", 0
    elif isinstance(media, MessageMediaDocument) and media.document:
        doc = media.document
        attrs = doc.attributes or []
        if any(isinstance(a, DocumentAttributeAnimated) for a in attrs):
            kind = "animation"
        elif any(isinstance(a, DocumentAttributeVideo) for a in attrs):
            kind = "video"
        elif (doc.mime_type or "").startswith("image/"):
            kind = "photo"
        else:
            return None  # stiker, audio, fayl va h.k. ko'chirilmaydi
        size = doc.size or 0
    else:
        return None

    async def download(target: Path) -> str | None:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            return await msg.download_media(file=str(target))
        except Exception:
            log.exception("media yuklanmadi %s/%s", msg.chat_id, msg.id)
            return None

    return MediaItem(kind=kind, size=size, download=download)


def build_incoming(messages: list[Message]) -> Incoming:
    messages = sorted(messages, key=lambda m: m.id)
    text = next((m.message for m in messages if m.message), "")
    media = [mi for m in messages if (mi := _media_item(m))]
    return Incoming(chat_id=messages[0].chat_id, msg_id=messages[-1].id, text=text, media=media)


async def _safe_process(messages: list[Message]) -> None:
    try:
        await process(build_incoming(messages))
    except Exception:
        log.exception("qayta ishlashda xato")


def register_handlers(client: TelegramClient) -> None:
    @client.on(events.NewMessage(func=lambda e: e.chat_id in _watched and not e.message.grouped_id))
    async def _single(event: events.NewMessage.Event):
        await _safe_process([event.message])

    @client.on(events.Album(func=lambda e: e.chat_id in _watched))
    async def _album(event: events.Album.Event):
        await _safe_process(list(event.messages))


async def catch_up(client: TelegramClient, limit: int = 30) -> None:
    """Bot o'chiq paytida chiqqan postlarni oladi. Yangi qo'shilgan manba (last_msg_id=0) uchun eski postlar olinmaydi."""
    async with db.session() as s:
        sources = (await s.execute(select(Source).where(Source.enabled.is_(True)))).scalars().all()
        pairs = {}
        for src in sources:
            pairs.setdefault(src.chat_id, []).append(src)
    for chat_id, srcs in pairs.items():
        min_id = min(s.last_msg_id or 0 for s in srcs)
        try:
            if min_id == 0:
                latest = await client.get_messages(chat_id, limit=1)
                if latest:
                    await _set_last_id(chat_id, latest[0].id)
                continue
            msgs = await client.get_messages(chat_id, min_id=min_id, limit=limit)
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds + 1)
            continue
        except Exception:
            log.exception("catch-up xato: %s", chat_id)
            continue
        groups: dict[int, list[Message]] = {}
        for m in sorted(msgs, key=lambda x: x.id):
            if m.action:  # xizmat xabarlari
                continue
            groups.setdefault(m.grouped_id or -m.id, []).append(m)
        for g in groups.values():
            await _safe_process(g)


async def _set_last_id(chat_id: int, msg_id: int) -> None:
    async with db.session() as s:
        for src in (await s.execute(select(Source).where(Source.chat_id == chat_id))).scalars():
            if (src.last_msg_id or 0) < msg_id:
                src.last_msg_id = msg_id
        await s.commit()


_INVITE_RE = re.compile(r"(?:t\.me|telegram\.me)/(?:\+|joinchat/)([\w-]+)")
_USERNAME_RE = re.compile(r"(?:@|(?:https?://)?(?:t\.me|telegram\.me)/)([A-Za-z][\w]{3,})")


async def resolve_and_join(client: TelegramClient, link: str) -> tuple[int, str | None, str, int]:
    """Link/username bo'yicha kanalni topadi, kerak bo'lsa a'zo bo'ladi.

    (chat_id, username, title, oxirgi_msg_id) qaytaradi. Oxirgi id dan eskilari ko'chirilmaydi.
    """
    link = link.strip()
    m = _INVITE_RE.search(link)
    if m:
        h = m.group(1)
        invite = await client(CheckChatInviteRequest(h))
        if isinstance(invite, ChatInviteAlready):
            entity = invite.chat
        else:
            try:
                upd = await client(ImportChatInviteRequest(h))
                entity = upd.chats[0]
            except UserAlreadyParticipantError:
                invite = await client(CheckChatInviteRequest(h))
                entity = invite.chat
    else:
        m = _USERNAME_RE.search(link)
        ref: str | int = m.group(1) if m else link
        if isinstance(ref, str) and re.fullmatch(r"-?\d+", ref):
            ref = int(ref)
        entity = await client.get_entity(ref)
        if getattr(entity, "left", False):
            await client(JoinChannelRequest(entity))
    chat_id = utils.get_peer_id(entity)
    latest = await client.get_messages(entity, limit=1)
    last_id = latest[0].id if latest else 0
    return chat_id, getattr(entity, "username", None), getattr(entity, "title", "") or "", last_id


def create_client() -> TelegramClient:
    s = get_settings()
    return TelegramClient(s.session_path, s.api_id, s.api_hash)

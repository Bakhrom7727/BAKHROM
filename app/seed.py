"""Birinchi ishga tushishda standart yo'nalishlarni yaratadi (DB bo'sh bo'lsa)."""
from __future__ import annotations

from sqlalchemy import func, select

from app import db
from app.models import DEFAULT_TEMPLATE, Direction

DEFAULT_DIRECTIONS = [
    ("🏠", "Uy-joy"),
    ("🚗", "AvtoSavdo"),
    ("🏡", "Dacha"),
    ("📰", "Yangiliklar"),
]


async def seed_defaults() -> None:
    async with db.session() as s:
        if await s.scalar(select(func.count(Direction.id))):
            return
        for emoji, name in DEFAULT_DIRECTIONS:
            d = Direction(name=name, emoji=emoji, template=DEFAULT_TEMPLATE)
            if name == "Yangiliklar":
                # Yangiliklarda telefon kerak emas, rasmsiz post ham bo'ladi
                d.template = "{text}\n\n{footer}"
                d.interval_minutes = 5
            else:
                d.require_media = True
            s.add(d)
        await s.commit()

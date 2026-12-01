"""Jarayon ichidagi umumiy obyektlar (bot, userbot) — modullar o'rtasida ulashish uchun."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from aiogram import Bot
    from telethon import TelegramClient

bot: "Bot | None" = None
client: "TelegramClient | None" = None

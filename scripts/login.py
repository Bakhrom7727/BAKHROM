"""Userbot sessiyasini yaratish (bir marta). Telefon raqam va Telegram kodi so'raladi.

Ishga tushirish: python scripts/login.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from telethon import TelegramClient  # noqa: E402


async def main():
    s = get_settings()
    Path(s.session_path).parent.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(s.session_path, s.api_id, s.api_hash)
    await client.start()
    me = await client.get_me()
    print(f"✅ Ulandi: {me.first_name} (id {me.id}). Sessiya: {s.session_path}.session")
    await client.disconnect()


asyncio.run(main())

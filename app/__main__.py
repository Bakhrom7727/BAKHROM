"""Ishga tushirish: python -m app"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.fsm.storage.memory import MemoryStorage

from app import db, pipeline, runtime, userbot
from app.bot import admin, review
from app.config import get_settings
from app.publisher import run_publisher
from app.seed import seed_defaults


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("telethon").setLevel(logging.WARNING)
    settings = get_settings()

    await db.init_db(settings.database_url)
    await seed_defaults()

    bot = Bot(settings.bot_token)
    runtime.bot = bot

    client = userbot.create_client()
    await client.connect()
    if not await client.is_user_authorized():
        raise SystemExit("Userbot sessiyasi yo'q. Avval: python scripts/login.py")
    runtime.client = client
    userbot.register_handlers(client)
    await userbot.refresh_watched()

    pipeline.on_review_needed = review.notify_admins

    dp = Dispatcher(storage=MemoryStorage())
    is_admin = F.from_user.id.in_(set(settings.admin_ids))
    for r in (admin.router, review.router):
        r.message.filter(is_admin)
        r.callback_query.filter(is_admin)
    dp.include_routers(review.router, admin.router)

    asyncio.create_task(userbot.catch_up(client))
    asyncio.create_task(run_publisher(bot))
    try:
        await asyncio.gather(dp.start_polling(bot), client.run_until_disconnected())
    finally:
        await bot.session.close()
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())

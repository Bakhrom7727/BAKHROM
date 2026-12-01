from __future__ import annotations

from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models import Base, Setting

_engine = None
Session: async_sessionmaker[AsyncSession] | None = None


async def init_db(url: str) -> async_sessionmaker[AsyncSession]:
    global _engine, Session
    if url.startswith("sqlite"):
        db_path = url.split("///", 1)[-1]
        if db_path and db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    _engine = create_async_engine(url, future=True)
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(_engine, expire_on_commit=False)
    return Session


def session() -> AsyncSession:
    assert Session is not None, "init_db() chaqirilmagan"
    return Session()


async def get_setting(key: str, default: str | None = None) -> str | None:
    async with session() as s:
        row = await s.get(Setting, key)
        return row.value if row else default


async def set_setting(key: str, value: str) -> None:
    async with session() as s:
        row = await s.get(Setting, key)
        if row:
            row.value = value
        else:
            s.add(Setting(key=key, value=value))
        await s.commit()


async def autopost_enabled() -> bool:
    return (await get_setting("autopost", "1")) == "1"

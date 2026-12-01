from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str
    api_id: int
    api_hash: str
    session_path: str = "data/userbot"
    admin_ids: Annotated[list[int], NoDecode] = []
    database_url: str = "sqlite+aiosqlite:///data/bot.db"
    media_dir: Path = Path("data/media")
    timezone: str = "Asia/Tashkent"
    dedupe_days: int = 5
    phash_max_distance: int = 6
    publish_tick_seconds: int = 15
    # Bot API orqali yuklash limiti (MB). Undan katta fayllarni userbot yuboradi.
    bot_upload_limit_mb: int = 49

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _split_ids(cls, v):
        if isinstance(v, str):
            return [int(x) for x in v.replace(" ", "").split(",") if x]
        if isinstance(v, int):
            return [v]
        return v


@lru_cache
def get_settings() -> Settings:
    s = Settings()  # type: ignore[call-arg]
    s.media_dir.mkdir(parents=True, exist_ok=True)
    return s

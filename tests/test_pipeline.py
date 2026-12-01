"""Pipeline integratsiya testi: SQLite xotirada, Telegramsiz."""
import os

import pytest
from PIL import Image

os.environ.setdefault("BOT_TOKEN", "1:x")
os.environ.setdefault("API_ID", "1")
os.environ.setdefault("API_HASH", "x")


@pytest.fixture
async def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    from app.config import get_settings

    get_settings.cache_clear()
    from app import db
    from app.models import Direction, Source

    await db.init_db(f"sqlite+aiosqlite:///{tmp_path}/t.db")
    async with db.session() as s:
        d = Direction(name="Uy-joy", emoji="🏠", phone="+998 99 000 00 00", footer="Bizning kanal", require_media=True)
        s.add(d)
        await s.flush()
        s.add(Source(direction_id=d.id, chat_id=-1001, username="src1", last_msg_id=10))
        s.add(Source(direction_id=d.id, chat_id=-1002, username="src2", last_msg_id=10))
        await s.commit()
    yield tmp_path


def _photo_item(tmp_path, color):
    from app.pipeline import MediaItem

    async def dl(target):
        target.parent.mkdir(parents=True, exist_ok=True)
        p = f"{target}.jpg"
        img = Image.new("RGB", (64, 64), color)
        for x in range(32):
            img.putpixel((x, x), (0, 0, 0))
        img.save(p)
        return p

    return MediaItem(kind="photo", size=1000, download=dl)


async def test_flow(setup):
    from app import db
    from app.models import Post, PostStatus
    from app.pipeline import Incoming, process

    tmp = setup
    text = "Sotiladi 3 xonali kvartira Farg'ona markazida\nTel: 90 123 45 67\n@begona"
    ids = await process(Incoming(-1001, 11, text, [_photo_item(tmp, (200, 10, 10))]))
    assert len(ids) == 1
    async with db.session() as s:
        p = await s.get(Post, ids[0])
    assert p.status == PostStatus.QUEUED
    assert "+998 99 000 00 00" in p.final_text and "123 45 67" not in p.final_text and "@begona" not in p.final_text
    assert p.media and os.path.exists(p.media[0]["path"])

    # eski msg id qayta ishlanmaydi
    assert await process(Incoming(-1001, 11, text, [])) == []

    # boshqa kanalda xuddi shu e'lon -> dublikat
    ids2 = await process(Incoming(-1002, 50, text, [_photo_item(tmp, (200, 10, 10))]))
    async with db.session() as s:
        p2 = await s.get(Post, ids2[0])
    assert p2.status == PostStatus.DUPLICATE

    # matn boshqa, rasm bir xil -> dublikat (pHash)
    ids3 = await process(Incoming(-1002, 51, "Boshqacha yozilgan e'lon matni kvartira haqida", [_photo_item(tmp, (200, 10, 10))]))
    async with db.session() as s:
        p3 = await s.get(Post, ids3[0])
    assert p3.status == PostStatus.DUPLICATE and p3.reason == "rasm bir xil"

    # rasmsiz -> filtr
    ids4 = await process(Incoming(-1002, 52, "Rasmsiz e'lon, uy sotiladi arzon narxda", []))
    async with db.session() as s:
        p4 = await s.get(Post, ids4[0])
    assert p4.status == PostStatus.FILTERED

"""DB modellari.

Direction (yo'nalish) — universal qoida: manba kanallar -> filtrlar -> shablon -> target kanal.
Yo'nalishlar DB'da saqlanadi, admin paneldan istalgancha qo'shiladi.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


DEFAULT_TEMPLATE = "{text}\n\n📞 {phone}\n{footer}"


class PostStatus:
    PENDING_REVIEW = "pending_review"
    QUEUED = "queued"
    PUBLISHED = "published"
    REJECTED = "rejected"
    FILTERED = "filtered"
    DUPLICATE = "duplicate"
    FAILED = "failed"


class Direction(Base):
    __tablename__ = "directions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    emoji: Mapped[str] = mapped_column(String(8), default="📢")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # Bizning (target) kanal
    target_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    target_title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Shablon
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    footer: Mapped[str | None] = mapped_column(Text, nullable=True)
    template: Mapped[str] = mapped_column(Text, default=DEFAULT_TEMPLATE)

    # Nashr rejimi: "auto" — darhol navbatga, "review" — admin tasdiqlaydi
    mode: Mapped[str] = mapped_column(String(16), default="auto")
    interval_minutes: Mapped[int] = mapped_column(Integer, default=10)
    quiet_start: Mapped[int | None] = mapped_column(Integer, nullable=True, default=0)  # soat, mahalliy
    quiet_end: Mapped[int | None] = mapped_column(Integer, nullable=True, default=7)
    daily_limit: Mapped[int] = mapped_column(Integer, default=0)  # 0 = cheksiz

    # Filtrlar
    require_media: Mapped[bool] = mapped_column(Boolean, default=False)
    min_text_len: Mapped[int] = mapped_column(Integer, default=15)
    stop_words: Mapped[list] = mapped_column(JSON, default=list)
    required_words: Mapped[list] = mapped_column(JSON, default=list)
    # Qo'shimcha o'chiriladigan iboralar/regexlar
    cleanup_patterns: Mapped[list] = mapped_column(JSON, default=list)

    last_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sources: Mapped[list[Source]] = relationship(back_populates="direction", cascade="all, delete-orphan")

    @property
    def title(self) -> str:
        return f"{self.emoji} {self.name}"


class Source(Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("direction_id", "chat_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    direction_id: Mapped[int] = mapped_column(ForeignKey("directions.id", ondelete="CASCADE"))
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_msg_id: Mapped[int] = mapped_column(BigInteger, default=0)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    direction: Mapped[Direction] = relationship(back_populates="sources")

    @property
    def label(self) -> str:
        return f"@{self.username}" if self.username else (self.title or str(self.chat_id))


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (UniqueConstraint("direction_id", "source_chat_id", "source_msg_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    direction_id: Mapped[int] = mapped_column(ForeignKey("directions.id", ondelete="CASCADE"), index=True)
    source_chat_id: Mapped[int] = mapped_column(BigInteger)
    source_msg_id: Mapped[int] = mapped_column(BigInteger)
    source_label: Mapped[str | None] = mapped_column(String(128), nullable=True)

    original_text: Mapped[str] = mapped_column(Text, default="")
    final_text: Mapped[str] = mapped_column(Text, default="")
    # [{"type": "photo"|"video"|"document", "path": "...", "size": int}]
    media: Mapped[list] = mapped_column(JSON, default=list)

    text_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    phashes: Mapped[list] = mapped_column(JSON, default=list)

    status: Mapped[str] = mapped_column(String(24), index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_msg_ids: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Setting(Base):
    """Global kalit-qiymat sozlamalar (masalan autopost yoqilganmi)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)

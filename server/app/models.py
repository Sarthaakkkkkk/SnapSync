"""Photo metadata model — one row per unique photo on this laptop."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Photo(Base):
    __tablename__ = "photos"

    # Random hex id (public handle returned to the phone).
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: uuid.uuid4().hex)
    # Original client filename, basename only — metadata, NEVER a path.
    original_filename: Mapped[str] = mapped_column(String(255))
    # Server-generated safe name of the stored file.
    stored_filename: Mapped[str] = mapped_column(String(255))
    # Path relative to the storage dir, e.g. "2026/10/20261001_ab12cd34ef56.jpg".
    relative_path: Mapped[str] = mapped_column(String(512))
    size: Mapped[int] = mapped_column(Integer)
    mime_type: Mapped[str] = mapped_column(String(64))
    # SHA-256 of the exact bytes. UNIQUE: the dedupe/idempotency key —
    # re-uploading identical bytes returns the existing row, no second file.
    checksum: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Optional phone identifier sent with the upload.
    device_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )


class FileRecord(Base):
    """One row per unique generic file (any type) — POST /api/v1/files.

    Separate table from `photos` on purpose: no migration of existing photo
    rows, and the two endpoints dedupe independently of each other.
    """

    __tablename__ = "files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: uuid.uuid4().hex)
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_filename: Mapped[str] = mapped_column(String(255))
    relative_path: Mapped[str] = mapped_column(String(512))
    size: Mapped[int] = mapped_column(Integer)
    # Best-effort MIME guessed from the filename — metadata only.
    content_type: Mapped[str] = mapped_column(String(64))
    # SHA-256 of the exact bytes. UNIQUE: the dedupe/idempotency key for /files.
    checksum: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    device_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), index=True
    )

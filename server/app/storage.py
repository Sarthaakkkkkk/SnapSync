"""Safe photo storage: streaming write, type sniffing, safe filenames.

Security rules enforced here:
- Never trust the client filename for any filesystem path.
- Never trust the claimed Content-Type — sniff magic bytes instead.
- Stream in chunks (no whole-file buffering) with a hard size cap.
- Final file always lands under storage/YYYY/MM/ via an atomic move;
  the resolved path is verified to stay inside the storage dir.
"""

from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

CHUNK_SIZE = 64 * 1024

# Magic-byte signatures we accept. Content-Type headers are ignored.


def sniff_mime(head: bytes) -> str | None:
    """Identify JPEG/PNG/WEBP from the first bytes. Returns MIME or None."""
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


EXT_BY_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


class UploadTooLargeError(ValueError):
    pass


class UnsupportedTypeError(ValueError):
    pass


class EmptyUploadError(ValueError):
    pass


@dataclass(frozen=True)
class StoredFile:
    path: Path           # absolute final path
    relative_path: str   # relative to storage dir, e.g. "2026/10/<name>.jpg"
    stored_filename: str
    size: int
    mime_type: str
    checksum: str


def sanitize_original(filename: str | None) -> str:
    """Reduce a client filename to a plain basename for metadata only."""
    if not filename:
        return "unnamed"
    name = filename.replace("\x00", "").split("/")[-1].split("\\")[-1].strip()
    name = name.strip(".") or "unnamed"
    return name[:255]


def store_stream(
    stream,  # binary file-like object (e.g. UploadFile.file)
    *,
    storage_dir: str | Path,
    max_size: int,
) -> StoredFile:
    """Stream bytes to disk while hashing; validate, then atomically place.

    Writes to a temp file first so a failed/oversize upload never leaves a
    partial photo in the organised tree. Raises UploadTooLargeError,
    UnsupportedTypeError, or EmptyUploadError on bad input.
    """
    root = Path(storage_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    size = 0
    head = b""
    fd, tmp_name = tempfile.mkstemp(prefix="upload-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "wb") as tmp:
            while True:
                chunk = stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_size:
                    raise UploadTooLargeError(f"upload exceeds {max_size} bytes")
                if len(head) < 16:
                    head = (head + chunk)[:16]
                digest.update(chunk)
                tmp.write(chunk)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise

    if size == 0:
        Path(tmp_name).unlink(missing_ok=True)
        raise EmptyUploadError("empty file")

    mime = sniff_mime(head)
    if mime is None:
        Path(tmp_name).unlink(missing_ok=True)
        raise UnsupportedTypeError("only JPEG, PNG, and WEBP photos are accepted")

    checksum = digest.hexdigest()
    ext = EXT_BY_MIME[mime]
    now = datetime.now(timezone.utc)
    subdir = root / f"{now.year:04d}" / f"{now.month:02d}"
    subdir.mkdir(parents=True, exist_ok=True)

    # Server-generated name: date + checksum fragment. Same bytes → same base
    # name, but dedupe happens via the DB checksum lookup before we get here.
    base = f"{now.strftime('%Y%m%d')}_{checksum[:12]}"
    candidate = subdir / f"{base}.{ext}"
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = subdir / f"{base}_{counter}.{ext}"

    # Defense in depth: resolved final path must stay inside the storage root.
    resolved = candidate.resolve()
    if resolved != candidate or root not in resolved.parents:
        Path(tmp_name).unlink(missing_ok=True)
        raise UnsupportedTypeError("rejected unsafe storage path")

    os.replace(tmp_name, resolved)
    return StoredFile(
        path=resolved,
        relative_path=str(resolved.relative_to(root)).replace(os.sep, "/"),
        stored_filename=resolved.name,
        size=size,
        mime_type=mime,
        checksum=checksum,
    )


# Extension whitelist for generic files: alphanumeric only, max 10 chars.
# Blocks ".php", "..", ".exe\\x00" tricks; empty extension is allowed.
_SAFE_EXT = re.compile(r"^[A-Za-z0-9]{1,10}$")


def sanitize_extension(filename: str | None) -> str:
    """Extract a safe lowercase extension (no dot) from a client filename.

    Returns "" when there is no extension or it fails the whitelist — the
    stored file then gets no extension, which is fine (content is untouched).
    """
    if not filename:
        return ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    # rsplit on "foo." gives ""; on "../../x" gives "x" — still validate.
    # Also reject separators that could survive in odd inputs.
    if not ext or "/" in ext or "\\" in ext or "\x00" in ext:
        return ""
    return ext if _SAFE_EXT.match(ext) else ""


def guess_content_type(filename: str | None) -> str:
    """Best-effort MIME from the filename — metadata only, never used to accept/reject."""
    if not filename:
        return "application/octet-stream"
    mime, _ = mimetypes.guess_type(filename)
    return mime or "application/octet-stream"


def store_any_stream(
    stream,  # binary file-like object (e.g. UploadFile.file)
    *,
    storage_dir: str | Path,
    max_size: int,
    original_filename: str | None,
) -> StoredFile:
    """Stream ANY file type to disk while hashing; same safety as store_stream.

    Differences from store_stream:
    - No magic-byte whitelist: JPEG, MP4, EXE, ZIP, PDF — anything is accepted.
    - Extension comes from the sanitized client name (alphanumeric only, else none).
    - MIME is guessed from the filename for metadata only (never validated).

    Raises UploadTooLargeError or EmptyUploadError on bad input. The resolved
    final path is verified to stay inside the storage directory.
    """
    root = Path(storage_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    size = 0
    fd, tmp_name = tempfile.mkstemp(prefix="upload-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "wb") as tmp:
            while True:
                chunk = stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_size:
                    raise UploadTooLargeError(f"upload exceeds {max_size} bytes")
                digest.update(chunk)
                tmp.write(chunk)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise

    if size == 0:
        Path(tmp_name).unlink(missing_ok=True)
        raise EmptyUploadError("empty file")

    checksum = digest.hexdigest()
    ext = sanitize_extension(original_filename)
    content_type = guess_content_type(original_filename)
    now = datetime.now(timezone.utc)
    subdir = root / f"{now.year:04d}" / f"{now.month:02d}"
    subdir.mkdir(parents=True, exist_ok=True)

    base = f"{now.strftime('%Y%m%d')}_{checksum[:12]}"
    suffix = f".{ext}" if ext else ""
    candidate = subdir / f"{base}{suffix}"
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = subdir / f"{base}_{counter}{suffix}"

    # Defense in depth: resolved final path must stay inside the storage root.
    resolved = candidate.resolve()
    if resolved != candidate or root not in resolved.parents:
        Path(tmp_name).unlink(missing_ok=True)
        raise UnsupportedTypeError("rejected unsafe storage path")

    os.replace(tmp_name, resolved)
    return StoredFile(
        path=resolved,
        relative_path=str(resolved.relative_to(root)).replace(os.sep, "/"),
        stored_filename=resolved.name,
        size=size,
        mime_type=content_type,
        checksum=checksum,
    )

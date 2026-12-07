"""SnapSync FastAPI application — Phase 1: foundation + health check."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db, init_db
from app.models import FileRecord, Photo
from app.schemas import FileUploadResponse, PhotoUploadResponse
from app.storage import (
    EmptyUploadError,
    UnsupportedTypeError,
    UploadTooLargeError,
    sanitize_original,
    store_any_stream,
    store_stream,
)

# Ensure our log records reach the console even when the host (uvicorn/pytest)
# only configures its own loggers. No-op if handlers already exist.
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [snapsync] %(message)s",
)

logger = logging.getLogger("snapsync")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("SnapSync server started (host=%s port=%s)", settings.host, settings.port)
    init_db()
    yield


app = FastAPI(title="SnapSync", version="0.1.0", lifespan=lifespan)


@app.exception_handler(Exception)
async def _unhandled_errors(request, exc: Exception) -> JSONResponse:  # type: ignore[no-untyped-def]
    # Never leak tracebacks to clients; log them server-side instead.
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/v1/health")
async def health() -> dict[str, str]:
    """Liveness probe used by the Android app's Test Connection button."""
    return {"status": "ok", "service": "SnapSync"}


def _to_response(photo: Photo, *, duplicate: bool) -> PhotoUploadResponse:
    return PhotoUploadResponse(
        photo_id=photo.id,
        filename=photo.stored_filename,
        original_filename=photo.original_filename,
        checksum=photo.checksum,
        size=photo.size,
        duplicate=duplicate,
    )


@app.post("/api/v1/photos", response_model=PhotoUploadResponse)
def upload_photo(
    file: UploadFile = File(...),
    device_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> PhotoUploadResponse:
    """Accept one photo (multipart field 'file'), store it, record metadata.

    Idempotent on exact bytes: re-uploading identical content returns the
    existing record with duplicate=true instead of writing a second file.
    """
    if device_id is not None and len(device_id) > 128:
        raise HTTPException(status_code=400, detail="device_id too long")
    original = sanitize_original(file.filename)

    try:
        stored = store_stream(
            file.file,
            storage_dir=settings.storage_dir,
            max_size=settings.max_upload_size,
        )
    except UploadTooLargeError as exc:
        logger.warning("upload rejected (too large): %s", original)
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UnsupportedTypeError as exc:
        logger.warning("upload rejected (type): %s", original)
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except EmptyUploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        file.file.close()

    logger.info("upload started: %s (%s)", original, stored.checksum[:12])

    existing = db.query(Photo).filter(Photo.checksum == stored.checksum).first()
    if existing is not None:
        stored.path.unlink(missing_ok=True)  # identical bytes already stored
        logger.info("upload duplicate: %s -> %s", original, existing.id)
        return _to_response(existing, duplicate=True)

    photo = Photo(
        original_filename=original,
        stored_filename=stored.stored_filename,
        relative_path=stored.relative_path,
        size=stored.size,
        mime_type=stored.mime_type,
        checksum=stored.checksum,
        device_id=device_id,
    )
    db.add(photo)
    try:
        db.commit()
    except IntegrityError:
        # Lost a race with an identical concurrent upload: return the winner.
        db.rollback()
        stored.path.unlink(missing_ok=True)
        existing = db.query(Photo).filter(Photo.checksum == stored.checksum).first()
        logger.info("upload duplicate (race): %s", stored.checksum[:12])
        return _to_response(existing, duplicate=True)  # type: ignore[arg-type]
    except Exception:
        # DB failed AFTER bytes were written: remove the orphan file so
        # filesystem and database stay consistent, then fail loudly.
        db.rollback()
        stored.path.unlink(missing_ok=True)
        logger.exception("upload failed (db): %s", original)
        raise HTTPException(status_code=500, detail="Failed to record upload")

    db.refresh(photo)
    logger.info("upload completed: %s -> %s (%d bytes)", original, photo.relative_path, photo.size)
    return _to_response(photo, duplicate=False)


def _to_file_response(record: FileRecord, *, duplicate: bool) -> FileUploadResponse:
    return FileUploadResponse(
        file_id=record.id,
        filename=record.stored_filename,
        original_filename=record.original_filename,
        checksum=record.checksum,
        size=record.size,
        content_type=record.content_type,
        duplicate=duplicate,
    )


@app.post("/api/v1/files", response_model=FileUploadResponse)
def upload_file(
    file: UploadFile = File(...),
    device_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
) -> FileUploadResponse:
    """Accept one file of ANY type (multipart field 'file'), store it, record metadata.

    No type whitelist: photos, videos, executables, archives — anything.
    Size cap is MAX_FILE_SIZE (default 1 GiB), enforced while streaming.
    Idempotent on exact bytes within this endpoint (SHA-256 dedupe).
    """
    if device_id is not None and len(device_id) > 128:
        raise HTTPException(status_code=400, detail="device_id too long")
    original = sanitize_original(file.filename)

    try:
        stored = store_any_stream(
            file.file,
            storage_dir=settings.files_dir,
            max_size=settings.max_file_size,
            original_filename=original,
        )
    except UploadTooLargeError as exc:
        logger.warning("file upload rejected (too large): %s", original)
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except EmptyUploadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        file.file.close()

    logger.info("file upload started: %s (%s)", original, stored.checksum[:12])

    existing = (
        db.query(FileRecord).filter(FileRecord.checksum == stored.checksum).first()
    )
    if existing is not None:
        stored.path.unlink(missing_ok=True)  # identical bytes already stored
        logger.info("file upload duplicate: %s -> %s", original, existing.id)
        return _to_file_response(existing, duplicate=True)

    record = FileRecord(
        original_filename=original,
        stored_filename=stored.stored_filename,
        relative_path=stored.relative_path,
        size=stored.size,
        content_type=stored.mime_type,
        checksum=stored.checksum,
        device_id=device_id,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        # Lost a race with an identical concurrent upload: return the winner.
        db.rollback()
        stored.path.unlink(missing_ok=True)
        existing = (
            db.query(FileRecord).filter(FileRecord.checksum == stored.checksum).first()
        )
        logger.info("file upload duplicate (race): %s", stored.checksum[:12])
        return _to_file_response(existing, duplicate=True)  # type: ignore[arg-type]
    except Exception:
        # DB failed AFTER bytes were written: remove the orphan file so
        # filesystem and database stay consistent, then fail loudly.
        db.rollback()
        stored.path.unlink(missing_ok=True)
        logger.exception("file upload failed (db): %s", original)
        raise HTTPException(status_code=500, detail="Failed to record upload")

    db.refresh(record)
    logger.info(
        "file upload completed: %s -> %s (%d bytes)",
        original,
        record.relative_path,
        record.size,
    )
    return _to_file_response(record, duplicate=False)


@app.get("/")
async def root() -> dict[str, object]:
    return {
        "service": "SnapSync",
        "version": "0.1.0",
        "health": "/api/v1/health",
        "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

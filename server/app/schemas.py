"""Pydantic response schemas for the photo API."""

from __future__ import annotations

from pydantic import BaseModel


class PhotoUploadResponse(BaseModel):
    success: bool = True
    photo_id: str
    filename: str
    original_filename: str
    checksum: str
    size: int
    # True when identical bytes were already stored: no second file written.
    duplicate: bool = False


class FileUploadResponse(BaseModel):
    """Response for POST /api/v1/files — same shape as photos, any file type."""

    success: bool = True
    file_id: str
    filename: str
    original_filename: str
    checksum: str
    size: int
    # MIME guessed from the original filename (metadata only, not validated).
    content_type: str
    # True when identical bytes were already stored: no second file written.
    duplicate: bool = False

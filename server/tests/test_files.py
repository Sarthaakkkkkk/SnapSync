"""Generic file upload tests (POST /api/v1/files): any type, dedupe, limits.

Isolated per-test storage dir + SQLite file, same pattern as test_upload.py.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import Base, get_db
from app.main import app
from app.models import FileRecord
from app.storage import sanitize_extension

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
EXE = b"MZ" + b"\x00" * 200  # Windows PE header — must be accepted
ZIP = b"PK\x03\x04" + b"\x00" * 200
GIF = b"GIF89a" + b"\x00" * 200


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    files = tmp_path / "files"
    photos = tmp_path / "photos"
    db_file = tmp_path / "test.db"
    test_settings = Settings(
        host="127.0.0.1",
        port=8000,
        log_level="warning",
        database_url=f"sqlite:///{db_file}",
        storage_dir=str(photos),
        files_dir=str(files),
        max_upload_size=25 * 1024 * 1024,
        max_file_size=25 * 1024 * 1024,
    )
    monkeypatch.setattr("app.main.settings", test_settings)

    test_engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(test_engine)
    TestingSession = sessionmaker(bind=test_engine, expire_on_commit=False)

    def _override():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c, files, photos, db_file, test_engine
    app.dependency_overrides.clear()
    test_engine.dispose()


def _files_under(path: Path) -> list[Path]:
    return [p for p in path.rglob("*") if p.is_file()] if path.exists() else []


def test_any_type_accepted(client) -> None:
    """JPEG, MP4, EXE, ZIP, GIF — all accepted on /files (no whitelist)."""
    c, files, photos, _, _ = client
    for name, payload in (
        ("IMG.jpg", JPEG),
        ("clip.mp4", MP4),
        ("setup.exe", EXE),
        ("archive.zip", ZIP),
        ("anim.gif", GIF),
    ):
        r = c.post("/api/v1/files", files={"file": (name, payload, "application/octet-stream")})
        assert r.status_code == 200, (name, r.text)
        body = r.json()
        assert body["success"] is True and body["duplicate"] is False
        assert body["checksum"] == hashlib.sha256(payload).hexdigest()
        assert body["size"] == len(payload)
    assert len(_files_under(files)) == 5
    # Nothing landed in the photos tree.
    assert _files_under(photos) == []


def test_extension_and_content_type(client) -> None:
    c, files, _, _, _ = client
    body = c.post("/api/v1/files", files={"file": ("clip.mp4", MP4, "video/mp4")}).json()
    assert body["filename"].endswith(".mp4")
    assert body["content_type"] == "video/mp4"
    # Organised tree: files/YYYY/MM/<file>
    stored = list(files.rglob(body["filename"]))
    assert len(stored) == 1
    assert len(stored[0].relative_to(files).parts) == 3
    assert stored[0].read_bytes() == MP4


def test_unknown_extension_still_accepted(client) -> None:
    c, files, _, _, _ = client
    r = c.post("/api/v1/files", files={"file": ("data.xyz123", b"hello", "text/plain")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"].endswith(".xyz123")
    assert body["content_type"]  # non-empty, best-effort


def test_duplicate_returns_existing_without_second_file(client) -> None:
    c, files, _, _, _ = client
    first = c.post("/api/v1/files", files={"file": ("one.mp4", MP4, "video/mp4")})
    second = c.post("/api/v1/files", files={"file": ("renamed.mp4", MP4, "video/mp4")})
    assert first.status_code == 200 and second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["file_id"] == first.json()["file_id"]
    assert second.json()["checksum"] == first.json()["checksum"]
    assert len(_files_under(files)) == 1  # no second copy on disk


def test_malicious_filenames_confined(client) -> None:
    c, files, _, db_file, _ = client
    evil_names = ["../../etc/evil.exe", "..\\..\\win.exe", "/abs/path.exe", "....//evil.exe"]
    for name in evil_names:
        payload = EXE + name.encode()  # distinct bytes per name
        r = c.post("/api/v1/files", files={"file": (name, payload, "application/octet-stream")})
        assert r.status_code == 200, (name, r.text)
        stored_name = r.json()["filename"]
        assert ".." not in stored_name and "/" not in stored_name and "\\" not in stored_name
        recorded = r.json()["original_filename"]
        assert ".." not in recorded and "/" not in recorded and "\\" not in recorded
    for p in _files_under(files):
        assert files in p.resolve().parents
    parent_files = [
        p for p in db_file.parent.iterdir() if p.is_file() and p.name != db_file.name
    ]
    assert parent_files == []


def test_sanitize_extension_unit() -> None:
    assert sanitize_extension("clip.mp4") == "mp4"
    assert sanitize_extension("ARCHIVE.ZIP") == "zip"
    assert sanitize_extension("noext") == ""
    assert sanitize_extension("weird.p hp") == ""  # space not allowed
    assert sanitize_extension("photo.jpg\x00") == ""  # null byte in ext → rejected
    assert sanitize_extension(None) == ""
    assert sanitize_extension("trailing.") == ""


def test_missing_file_returns_422(client) -> None:
    c, _, _, _, _ = client
    r = c.post("/api/v1/files", data={"device_id": "x"})
    assert r.status_code == 422


def test_empty_file_rejected(client) -> None:
    c, files, _, _, _ = client
    r = c.post("/api/v1/files", files={"file": ("empty.bin", b"", "application/octet-stream")})
    assert r.status_code == 400
    assert _files_under(files) == []


def test_oversized_file_rejected(client, monkeypatch: pytest.MonkeyPatch) -> None:
    c, files, _, _, _ = client
    from app.main import settings as route_settings

    small = Settings(
        host=route_settings.host,
        port=route_settings.port,
        log_level="warning",
        database_url=route_settings.database_url,
        storage_dir=route_settings.storage_dir,
        files_dir=route_settings.files_dir,
        max_upload_size=route_settings.max_upload_size,
        max_file_size=100,
    )
    monkeypatch.setattr("app.main.settings", small)
    big = b"MZ" + b"\x00" * 5000
    r = c.post("/api/v1/files", files={"file": ("big.exe", big, "application/octet-stream")})
    assert r.status_code == 413
    assert _files_under(files) == []  # temp cleaned up, nothing kept


def test_device_id_recorded(client) -> None:
    c, _, _, _, test_engine = client
    body = c.post(
        "/api/v1/files",
        files={"file": ("clip.mp4", MP4, "video/mp4")},
        data={"device_id": "pixel-8-test"},
    ).json()
    with sessionmaker(bind=test_engine)() as s:
        record = s.query(FileRecord).filter(FileRecord.id == body["file_id"]).one()
        assert record.device_id == "pixel-8-test"
        assert record.content_type == "video/mp4"


def test_metadata_matches_stored_file(client) -> None:
    c, files, _, _, test_engine = client
    body = c.post("/api/v1/files", files={"file": ("setup.exe", EXE, "application/octet-stream")}).json()
    with sessionmaker(bind=test_engine)() as s:
        record = s.query(FileRecord).filter(FileRecord.id == body["file_id"]).one()
        on_disk = (files / record.relative_path).read_bytes()
        assert record.size == len(on_disk) == body["size"]
        assert hashlib.sha256(on_disk).hexdigest() == record.checksum == body["checksum"]
        assert record.original_filename == "setup.exe"


def test_photos_endpoint_still_rejects_non_images(client) -> None:
    """Regression: /photos keeps its JPEG/PNG/WEBP whitelist (415 for others)."""
    c, _, photos, _, _ = client
    for name, payload in (("anim.gif", GIF), ("setup.exe", EXE), ("clip.mp4", MP4)):
        r = c.post("/api/v1/photos", files={"file": (name, payload, "application/octet-stream")})
        assert r.status_code == 415, (name, r.text)
    assert _files_under(photos) == []


def test_counts_independent_per_endpoint(client) -> None:
    """Same bytes via /photos and /files: stored once in each tree (independent dedupe)."""
    c, files, photos, _, test_engine = client
    c.post("/api/v1/photos", files={"file": ("a.jpg", JPEG, "image/jpeg")})
    r = c.post("/api/v1/files", files={"file": ("a.jpg", JPEG, "image/jpeg")})
    assert r.status_code == 200
    assert r.json()["duplicate"] is False  # different table: not seen as a photo dup
    assert len(_files_under(photos)) == 1
    assert len(_files_under(files)) == 1
    with sessionmaker(bind=test_engine)() as s:
        assert s.query(func.count(FileRecord.id)).scalar() == 1

"""Phase 2 tests: upload validation, safety, dedupe, persistence.

Each test gets an isolated storage dir + SQLite file, so results never
depend on order and nothing touches real data.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import Base, get_db
from app.main import app
from app.models import Photo
from app.storage import sanitize_original

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
WEBP = b"RIFF" + (108).to_bytes(4, "little") + b"WEBP" + b"VP8 " + b"\x00" * 96
GIF = b"GIF89a" + b"\x00" * 200  # unsupported: correct magic, wrong family


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    storage = tmp_path / "photos"
    db_file = tmp_path / "test.db"
    test_settings = Settings(
        host="127.0.0.1",
        port=8000,
        log_level="warning",
        database_url=f"sqlite:///{db_file}",
        storage_dir=str(storage),
        max_upload_size=25 * 1024 * 1024,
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
        yield c, storage, db_file, test_engine
    app.dependency_overrides.clear()
    test_engine.dispose()


def _files_under(path: Path) -> list[Path]:
    return [p for p in path.rglob("*") if p.is_file()] if path.exists() else []


def test_valid_jpeg_upload(client) -> None:
    c, storage, _, _ = client
    r = c.post("/api/v1/photos", files={"file": ("IMG_001.jpg", JPEG, "image/jpeg")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True and body["duplicate"] is False
    assert body["checksum"] == hashlib.sha256(JPEG).hexdigest()
    assert body["size"] == len(JPEG) and body["filename"].endswith(".jpg")

    stored = list(storage.rglob(body["filename"]))
    assert len(stored) == 1
    assert stored[0].read_bytes() == JPEG
    # Organised tree: storage/YYYY/MM/<file>
    assert len(stored[0].relative_to(storage).parts) == 3


def test_valid_png_upload_with_device_id(client) -> None:
    c, storage, _, test_engine = client
    r = c.post(
        "/api/v1/photos",
        files={"file": ("shot.png", PNG, "image/png")},
        data={"device_id": "pixel-8-test"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["filename"].endswith(".png")
    with sessionmaker(bind=test_engine)() as s:
        photo = s.query(Photo).filter(Photo.id == body["photo_id"]).one()
        assert photo.device_id == "pixel-8-test"
        assert photo.mime_type == "image/png"


def test_valid_webp_upload(client) -> None:
    c, _, _, _ = client
    r = c.post("/api/v1/photos", files={"file": ("a.webp", WEBP, "image/webp")})
    assert r.status_code == 200, r.text
    assert r.json()["filename"].endswith(".webp")


def test_unsupported_file_rejected_and_nothing_stored(client) -> None:
    c, storage, _, test_engine = client
    for name, payload in (("note.txt", b"hello world"), ("anim.gif", GIF)):
        r = c.post("/api/v1/photos", files={"file": (name, payload, "application/octet-stream")})
        assert r.status_code == 415, (name, r.text)
    assert _files_under(storage) == []
    with sessionmaker(bind=test_engine)() as s:
        assert s.query(func.count(Photo.id)).scalar() == 0


def test_duplicate_upload_returns_existing_without_second_file(client) -> None:
    c, storage, _, _ = client
    first = c.post("/api/v1/photos", files={"file": ("one.jpg", JPEG, "image/jpeg")})
    second = c.post("/api/v1/photos", files={"file": ("renamed.jpg", JPEG, "image/jpeg")})
    assert first.status_code == 200 and second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["photo_id"] == first.json()["photo_id"]
    assert second.json()["checksum"] == first.json()["checksum"]
    assert len(_files_under(storage)) == 1  # no second copy on disk


def test_malicious_filenames_stay_inside_storage(client) -> None:
    c, storage, db_file, _ = client
    evil_names = ["../../etc/evil.jpg", "..\\..\\win.jpg", "/abs/path.jpg", "....//evil.jpg"]
    for name in evil_names:
        payload = JPEG + name.encode()  # distinct bytes per name, still valid JPEG
        r = c.post("/api/v1/photos", files={"file": (name, payload, "image/jpeg")})
        assert r.status_code == 200, (name, r.text)
        stored_name = r.json()["filename"]
        assert ".." not in stored_name and "/" not in stored_name and "\\" not in stored_name
        recorded = r.json()["original_filename"]
        assert ".." not in recorded and "/" not in recorded and "\\" not in recorded
    # Every stored file resolves inside the storage dir; nothing escaped it.
    for p in _files_under(storage):
        assert storage in p.resolve().parents
    parent_files = [p for p in db_file.parent.iterdir() if p.is_file() and p.name != db_file.name]
    assert parent_files == []


def test_sanitize_original_unit() -> None:
    assert sanitize_original("../../etc/evil.jpg") == "evil.jpg"
    assert sanitize_original("a\x00b.jpg") == "ab.jpg"
    assert sanitize_original(None) == "unnamed"
    assert sanitize_original("...") == "unnamed"


def test_missing_file_returns_422(client) -> None:
    c, _, _, _ = client
    r = c.post("/api/v1/photos", data={"device_id": "x"})
    assert r.status_code == 422


def test_empty_file_rejected(client) -> None:
    c, storage, _, _ = client
    r = c.post("/api/v1/photos", files={"file": ("empty.jpg", b"", "image/jpeg")})
    assert r.status_code == 400
    assert _files_under(storage) == []


def test_oversized_upload_rejected(client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    c, storage, _, _ = client
    from app.main import settings as route_settings

    small = Settings(
        host=route_settings.host,
        port=route_settings.port,
        log_level="warning",
        database_url=route_settings.database_url,
        storage_dir=route_settings.storage_dir,
        max_upload_size=100,
    )
    monkeypatch.setattr("app.main.settings", small)
    big = b"\xff\xd8\xff\xe0" + b"\x00" * 5000
    r = c.post("/api/v1/photos", files={"file": ("big.jpg", big, "image/jpeg")})
    assert r.status_code == 413
    assert _files_under(storage) == []  # temp chunks cleaned up, nothing kept


def test_metadata_matches_stored_file(client) -> None:
    c, storage, _, test_engine = client
    body = c.post("/api/v1/photos", files={"file": ("IMG_001.jpg", JPEG, "image/jpeg")}).json()
    with sessionmaker(bind=test_engine)() as s:
        photo = s.query(Photo).filter(Photo.id == body["photo_id"]).one()
        on_disk = (storage / photo.relative_path).read_bytes()
        assert photo.size == len(on_disk) == body["size"]
        assert hashlib.sha256(on_disk).hexdigest() == photo.checksum == body["checksum"]
        assert photo.original_filename == "IMG_001.jpg"


def test_restart_persistence_same_db_file(client) -> None:
    """Simulate a server restart: fresh engine, same DB file → row + file survive."""
    c, storage, db_file, test_engine = client
    body = c.post("/api/v1/photos", files={"file": ("IMG_001.jpg", JPEG, "image/jpeg")}).json()
    test_engine.dispose()  # drop all connections, like a process exit

    fresh_engine = create_engine(f"sqlite:///{db_file}")
    try:
        with sessionmaker(bind=fresh_engine)() as s:
            photo = s.execute(select(Photo).where(Photo.id == body["photo_id"])).scalar_one()
            assert photo.checksum == hashlib.sha256(JPEG).hexdigest()
            assert (storage / photo.relative_path).read_bytes() == JPEG
    finally:
        fresh_engine.dispose()

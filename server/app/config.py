"""Central configuration for the SnapSync server.

Reads from environment variables, optionally loaded from a `.env` file
in the server directory. Phase 1 only needs HOST/PORT/LOG_LEVEL;
DATABASE_URL and STORAGE_DIR are reserved seams for Phases 2-3 so a
later Postgres/SQLite switch is a config change, not a rewrite.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv() -> None:
    """Minimal `.env` loader (stdlib only, no extra dependency).

    Only sets variables that are not already present in the environment,
    so real environment variables always win over the `.env` file.
    """
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip("\"'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()


def _getenv(name: str, default: str) -> str:
    return os.environ.get(name, default)


def _getenv_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Typed server settings."""

    host: str = field(default_factory=lambda: _getenv("HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: _getenv_int("PORT", 8000))
    log_level: str = field(default_factory=lambda: _getenv("LOG_LEVEL", "info"))
    # Database: Postgres when DATABASE_URL points there, else local SQLite file.
    # Same schema either way (SQLAlchemy) — switching is a config change.
    database_url: str = field(
        default_factory=lambda: _getenv("DATABASE_URL", "sqlite:///./snapsync.db")
    )
    storage_dir: str = field(default_factory=lambda: _getenv("STORAGE_DIR", "storage/photos"))
    # Root for POST /api/v1/files (any type). Parallel tree: storage/files/YYYY/MM/.
    files_dir: str = field(default_factory=lambda: _getenv("FILES_DIR", "storage/files"))
    # Refuse anything bigger than this (bytes) on POST /api/v1/photos. Prevents disk-fill abuse.
    max_upload_size: int = field(default_factory=lambda: _getenv_int("MAX_UPLOAD_SIZE", 25 * 1024 * 1024))
    # Cap for POST /api/v1/files (any file type, e.g. videos). Default 1 GiB.
    max_file_size: int = field(default_factory=lambda: _getenv_int("MAX_FILE_SIZE", 1024 * 1024 * 1024))


settings = Settings()

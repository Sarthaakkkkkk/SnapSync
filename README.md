# SnapSync

Back up photos and files from your Android phone to your own computer over local Wi-Fi — no cloud, no accounts.

SnapSync is a self-hosted, local-first backup tool. The Android app sends files to a small FastAPI server running on your PC. The server stores the bytes in dated folders and records metadata in a local database. It works on the same Wi-Fi or through Tailscale when you are away.

## Features

- Photo upload with content-based validation (JPEG, PNG, WEBP)
- Any-file upload: videos, PDFs, archives, executables, and more
- SHA-256 deduplication: identical bytes are stored only once, making retries safe
- Streaming uploads with hard size limits — no whole-file memory buffering
- Filename sanitization and path-traversal protection
- Atomic storage that keeps the filesystem and database consistent
- SQLite by default; PostgreSQL via a single config value
- Android app built with Material 3, the system Photo Picker, and the SAF file picker
- Upload progress and clear, specific error messages
- Backup-first design: deleting on the phone never deletes the PC copy

## How it works

```text
Android app (Kotlin / Compose)
        |  HTTP multipart over Wi-Fi or Tailscale
        v
FastAPI server (Python)
        |-- storage/photos/YYYY/MM/   image bytes
        |-- storage/files/YYYY/MM/    any file bytes
        `-- SQLite or PostgreSQL      metadata + SHA-256 dedupe
```

## Tech stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2, SQLite / PostgreSQL
- **Android:** Kotlin, Jetpack Compose Material 3, Retrofit / OkHttp, Gson, Coil, DataStore
- **Tests:** pytest (27 backend tests)

## Project structure

```text
SnapSync/
├── android/          # Android app (minSdk 29 / Android 10)
├── server/
│   ├── app/          # FastAPI application
│   ├── tests/        # pytest suite
│   ├── scripts/      # dev and test helper scripts
│   ├── requirements.txt
│   └── .env.example
├── docs/             # setup, API, database, and platform guides
├── start.md          # plain-language run guide
├── tasks.md          # roadmap and progress
└── notes.md          # development log
```

## Quick start

### 1. Run the server

Requirements: Python 3.12 recommended (3.10+) and pip.

```bash
cd server
python3 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
./scripts/start_dev.sh             # Windows: .\scripts\start_dev.ps1
```

Or run Uvicorn directly:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Verify it is running:

```bash
curl http://127.0.0.1:8000/api/v1/health
# {"status":"ok","service":"SnapSync"}
```

The server listens on port 8000. To upload from your phone, find your
computer's Wi-Fi IP (for example `192.168.1.10`) and use
`http://192.168.1.10:8000`.

### 2. Run the tests

```bash
cd server
source .venv/bin/activate
./scripts/run_tests.sh             # or: python -m pytest -v
# 27 passed
```

### 3. Build the Android app

1. Open the `android/` folder in Android Studio (Hedgehog or newer).
2. Let Gradle sync, enable USB debugging on your phone, then press **Run**.
3. Open SnapSync, enter `http://<laptop-ip>:8000`, and tap **Test Connection**.
4. Pick a photo or video, or browse for any file, then tap **Upload to PC**.

See `docs/android-setup.md` for detailed steps.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Liveness check used by the app's connection test |
| POST | `/api/v1/photos` | Upload a photo (JPEG / PNG / WEBP, 25 MiB cap) |
| POST | `/api/v1/files` | Upload any file type (1 GiB cap) |

Uploads use multipart form data with field `file` and an optional
`device_id`. See `docs/api.md` for request/response examples and error codes.

## Configuration

Copy `server/.env.example` to `server/.env` and edit as needed.

| Variable | Default | Description |
|---|---|---|
| `HOST` | `0.0.0.0` | Bind address |
| `PORT` | `8000` | Port |
| `DATABASE_URL` | `sqlite:///./snapsync.db` | SQLite or PostgreSQL URL |
| `STORAGE_DIR` | `storage/photos` | Photo storage root |
| `FILES_DIR` | `storage/files` | Generic file storage root |
| `MAX_UPLOAD_SIZE` | `26214400` | Photo cap in bytes (25 MiB) |
| `MAX_FILE_SIZE` | `1073741824` | File cap in bytes (1 GiB) |
| `LOG_LEVEL` | `info` | Logging level |

To use PostgreSQL instead of SQLite:

```bash
DATABASE_URL=postgresql+psycopg://snapsync:your-password@localhost:5432/snapsync
```

## Security and limitations

- Designed for local networks (Wi-Fi or Tailscale). **Do not expose port 8000
  to the public internet** — the v1 API has no authentication yet.
- Photos are validated by content (magic bytes), not by filename.
- Uploads are streamed with hard size limits and stored under server-generated
  names inside the storage directory.
- Deduplication is per endpoint: identical bytes are stored once for photos and
  once for generic files.
- Runtime data (`storage/`, `*.db`, `.env`, virtualenvs, Android builds) is
  gitignored and never committed.

## Status

- **Server:** health check, photo upload, generic file upload, deduplication,
  metadata database, and 27 tests — done.
- **Android:** manual photo/file upload, connection test, and progress UI —
  implemented; physical-device testing still required.
- **Not yet implemented:** Room upload queue, WorkManager background backup,
  authentication/pairing, mDNS discovery, and a web dashboard.

See `tasks.md` for the full roadmap.

## Documentation

- `docs/setup.md` — full server setup
- `docs/android-setup.md` — Android Studio and phone setup
- `docs/windows-setup.md` — Windows walkthrough
- `docs/api.md` — API reference
- `docs/database.md` — schema and storage design
- `start.md` — simple cause-and-effect run guide

## License

No license is included. All rights reserved by the author.

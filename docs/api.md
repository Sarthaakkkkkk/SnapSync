# SnapSync Server API (v1)

Base URL (Track 1): `http://<laptop-ip>:8000` — LAN (e.g. `192.168.1.10`) or Tailscale (`<tailscale-ip>`).
All responses are JSON. Errors use `{"detail": "..."}`.

## `GET /api/v1/health`

Liveness probe — the Android app's **Test Connection** button calls exactly this.

Response `200`:

```json
{ "status": "ok", "service": "SnapSync" }
```

## `POST /api/v1/photos`

Upload one **photo** (JPEG/PNG/WEBP only). Multipart form, field name **`file`** (the bytes), optional
text field **`device_id`** (max 128 chars, identifies the phone).

```bash
curl -F "file=@IMG_001.jpg" -F "device_id=pixel-8" http://127.0.0.1:8000/api/v1/photos
```

Success `200`:

```json
{
  "success": true,
  "photo_id": "c7727fa207f046808a970cd17d046fd0",
  "filename": "20260930_49435801819c.jpg",
  "original_filename": "IMG_001.jpg",
  "checksum": "49435801...",
  "size": 5004,
  "duplicate": false
}
```

* `filename` is the **server-generated** safe name, stored at
  `storage/photos/YYYY/MM/<filename>`. Your original name is only metadata.
* `duplicate: true` means identical bytes were already stored: the existing
  record is returned and **no second file is written**. This is what makes
  phone retries (e.g. response lost on flaky Wi-Fi) safe — upload again,
  get the same `photo_id`, no duplicate on disk.

Error codes:

| Code | Meaning | When |
|---|---|---|
| 400 | Bad request | Empty file, `device_id` too long |
| 413 | Too large | Bytes exceed `MAX_UPLOAD_SIZE` (default 25 MiB) |
| 415 | Unsupported type | Not JPEG/PNG/WEBP **by content** (magic bytes, not extension) |
| 422 | Missing file | No `file` part in the request |
| 500 | Server error | DB failed after bytes arrived (partial file is deleted, retry safely) |

Validation notes:

* Type is sniffed from magic bytes (`FF D8 FF` / PNG signature / `RIFF....WEBP`).
  Renaming `notes.txt` to `photo.jpg` is still rejected with 415.
* Filenames like `../../etc/evil.jpg` are reduced to a basename for metadata;
  storage paths never contain client input, and the resolved path is verified
  to stay inside the storage directory.
* Uploads stream in 64 KiB chunks with an incrementing SHA-256 — a 25 MB photo
  never sits fully in RAM, and oversize uploads abort mid-stream.

## `POST /api/v1/files`

Upload one file of **any type** — photos, videos, executables, archives, PDFs.
Same multipart contract as `/photos` (field **`file`**, optional **`device_id`**),
but **no type whitelist** and a much larger cap (`MAX_FILE_SIZE`, default 1 GiB).

```bash
curl -F "file=@clip.mp4" -F "device_id=pixel-8" http://127.0.0.1:8000/api/v1/files
```

Success `200`:

```json
{
  "success": true,
  "file_id": "9a1f0c2e8b7d4a6f5c3e2d1b0a998877",
  "filename": "20261029_1a2b3c4d5e6f.mp4",
  "original_filename": "clip.mp4",
  "checksum": "1a2b3c4d...",
  "size": 52428800,
  "content_type": "video/mp4",
  "duplicate": false
}
```

* Stored at `storage/files/YYYY/MM/<filename>` — a **separate tree** from photos.
* `content_type` is **guessed from the filename** (metadata only — never used to
  accept or reject; an unknown extension becomes `application/octet-stream`).
* Extension is kept only if it is alphanumeric, ≤10 chars (`.mp4`, `.exe` ok;
  weird characters → no extension). The stored name is always server-generated.
* `duplicate: true` = identical bytes already in the **files** table → no second
  copy. Dedupe is **per endpoint**: the same bytes sent once to `/photos` and
  once to `/files` are stored once in each tree (independent tables).

Error codes: same as `/photos` (400 empty/`device_id`, 413 over `MAX_FILE_SIZE`,
422 missing, 500 DB) — **except no 415**: every type is accepted.

## `GET /`

Info only: `{"service": "SnapSync", "version": "0.1.0", "health": "/api/v1/health", ...}`.

## Configuration (env / `.env`)

| Variable | Default | Effect |
|---|---|---|
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Bind address/port |
| `DATABASE_URL` | `sqlite:///./snapsync.db` | Postgres (`postgresql+psycopg://...`) or SQLite file |
| `STORAGE_DIR` | `storage/photos` | Photo root — files ONLY ever land under `YYYY/MM/` here |
| `FILES_DIR` | `storage/files` | Generic-file root for `/files` — same `YYYY/MM/` layout |
| `MAX_UPLOAD_SIZE` | `26214400` | Photo byte cap (25 MiB), enforced while streaming |
| `MAX_FILE_SIZE` | `1073741824` | Generic-file byte cap (1 GiB), enforced while streaming |
| `LOG_LEVEL` | `info` | `debug` for verbose upload logs |

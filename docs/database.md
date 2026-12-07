# SnapSync Database

One metadata row per unique item. Photo bytes live on the filesystem
(`STORAGE_DIR/YYYY/MM/`), generic files under `FILES_DIR/YYYY/MM/`; the database
is the "notebook about the files": who, what, where, and the checksum that
proves identity.

## Engine

SQLAlchemy 2, sync sessions. Backend is chosen by `DATABASE_URL` only:

* Default: SQLite file (`sqlite:///./snapsync.db`) — zero setup, used by tests (temp files).
* Track 1: local Postgres (`postgresql+psycopg://snapsync:...@localhost:5432/snapsync`).
  Create once: `CREATE USER snapsync ...; CREATE DATABASE snapsync OWNER snapsync;`
  (+ a `snapsync_test` DB if you ever run manual Postgres checks).

Same models both ways — switching backends is a config change, not a rewrite.

## Schema — two tables, one per endpoint

### `photos` (written by `POST /api/v1/photos`)

| Column | Type | Notes |
|---|---|---|
| `id` | String(36) PK | Random hex handle returned as `photo_id` |
| `original_filename` | String(255) | Client basename, metadata ONLY, never a path |
| `stored_filename` | String(255) | Server-generated safe name |
| `relative_path` | String(512) | e.g. `2026/09/20260930_ab12cd34ef56.jpg`, relative to storage root |
| `size` | Integer | Exact byte count (verified against the file) |
| `mime_type` | String(64) | Sniffed `image/jpeg` / `image/png` / `image/webp` |
| `checksum` | String(64), **UNIQUE + indexed** | SHA-256 of the bytes — the dedupe/idempotency key |
| `device_id` | String(128), nullable, indexed | Optional phone identifier |
| `uploaded_at` | DateTime, indexed | UTC timestamp of the upload |

### `files` (written by `POST /api/v1/files` — any type)

Same columns as `photos` with two differences:

* Table name `files`; returned as `file_id`.
* `content_type` instead of `mime_type` — **guessed from the filename**
  (metadata only; the endpoint never validates type).

**Why two tables instead of one with a flag:** the `photos` table already
existed with real data. A separate table means zero migration and zero risk to
existing rows; each endpoint also dedupes independently (same bytes sent to
both endpoints = one row in each table, one file in each tree).

## Uniqueness / indexing decisions

* `checksum` UNIQUE **within each table**: identical bytes can never create two
  rows for that endpoint. A retry that arrives after the first commit (e.g.
  response lost on Wi-Fi) hits the lookup and returns the existing row with
  `duplicate: true`. A concurrent-race double insert hits `IntegrityError`,
  rolls back, deletes its redundant file, and returns the winner — same outcome.
* Indexes on `checksum` (dedupe lookup), `device_id` (per-phone listing later),
  `uploaded_at` (recent-backups ordering later).

## Filesystem ↔ DB consistency

Order of operations per upload (both endpoints): stream bytes to a **temp
file** → validate (photos: magic bytes + size; files: size only) → atomic move
into `YYYY/MM/` → checksum lookup → INSERT + commit.

* Validation failure → temp file deleted, no row. Nothing stored anywhere.
* DB error after the move → the stored file is deleted, then HTTP 500.
  Effect: you can always retry; there are never orphan files or phantom rows.
* Tables are created with `create_all` on server startup (`init_db`) — safe
  to run every boot, creates only what is missing (new `files` table appears
  automatically on first start after this update; old rows untouched).

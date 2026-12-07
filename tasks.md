# SnapSync Tasks — Track 1 (personal build)

> Updated after every build. `[x]` = done and verified, `[ ]` = remaining.

**Progress: 7 / 12 done (58%)** — Build 4 (generic file upload) done 2026-10-29 server-side (27 tests green); Android side scaffolded, needs Studio compile + device test.

## Phase 0 — Environment + setup docs

* [x] `docs/setup.md` written (Git, Python+venv, Studio/SDK/ADB, JDK, firewall, Postgres, start-from-zero)

## Phase 1 — PC server foundation

* [x] FastAPI scaffold (config, logging, error handling)
* [x] `GET /api/v1/health` returns `{"status":"ok","service":"SnapSync"}`
* [x] pytest health tests green (2 passed)
* [x] Verified running via Uvicorn (localhost + Tailscale IP, HTTP 200)
* [x] `tasks.md` + `notes.md` created and updated

## Phase 2 — Photo upload API (done 2026-10-01)

* [x] `POST /api/v1/photos` (JPEG/PNG/WEBP by magic bytes, 25 MiB streaming cap, safe server-generated names, SHA-256, checksum dedupe)
* [x] Tests: 14 passed — success (JPEG/PNG/WEBP), unsupported (415), invalid/empty (400), missing (422), duplicate (no 2nd file), path traversal (confined), oversize 413, restart persistence
* [x] Live curl verification incl. 30 MB oversize, traversal name, kill + restart with same photo_id
* [x] `docs/api.md` written

## Phase 3 — Database (Postgres via SQLAlchemy) (done 2026-10-01)

* [x] Metadata schema (photos table, checksum UNIQUE, device/uploaded_at indexes) + `docs/database.md`
* [x] Filesystem + DB stay consistent on failure (temp-file + atomic move + orphan cleanup)
* [x] Note: Postgres 18 verified running but no role/DB creatable without sudo — default is SQLite file, Postgres via `DATABASE_URL` (same schema; your setup steps in `docs/setup.md`)

## Phases 4–7 — Android app, part 1: manual flow (scaffolded 2026-10-01, NOT compiled here)

* [x] Gradle project (minSdk 29, target/compile 34, Compose M3 BOM, Retrofit/OkHttp/Gson, Coil, DataStore)
* [x] Home (server field, Test Connection → /health, Connected/Failed UI) + Settings (server, about)
* [x] System Photo Picker (+ GetContent fallback) → preview → streaming multipart upload → progress/result
* [x] Specific error messages (unreachable/refused/timeout/413/415), cleartext config for LAN-only V1
* [x] Unit test for URL normalisation (`UrlNormalizeTest`, runs on first Gradle test)
* [ ] COMPILE on your machine (no SDK here) — open `android/` in Studio, sync, Make Project
* [ ] REQUIRES PHYSICAL DEVICE TEST — install, Test Connection, first upload (`docs/android-setup.md` §6)

## Build 4 — Generic file upload, any type (server done 2026-10-29)

* [x] `POST /api/v1/files` — no type whitelist (photos/videos/exe/zip/PDF…), `MAX_FILE_SIZE` default 1 GiB, SHA-256 dedupe in new `files` table, same safety (streaming, temp+atomic move, path confinement)
* [x] New `FileRecord` model + `storage/files/YYYY/MM/` tree — zero migration, `/photos` untouched
* [x] Extension sanitized (alphanumeric ≤10 chars, else none); `content_type` guessed from filename (metadata only)
* [x] Tests: 27 passed (14 old + 13 new) — any-type success, dedupe, 413/400/422, traversal confined, `/photos` still 415s non-images (regression), independent dedupe per endpoint
* [x] Android: two buttons — Photo/Video (Photo Picker `ImageAndVideo`) + Browse files (SAF `OpenDocument */*`); all uploads → `/files`; B/KB/MB/GB size display
* [ ] COMPILE + PHYSICAL DEVICE TEST on your machine (no SDK here) — rebuild in Studio, test a video + an exe upload

## Phase 8 — Android local queue (Room) — NOT started (after manual flow proves reliable)

## Phase 8 — Android local queue (Room)

* [ ] PENDING/UPLOADING/UPLOADED/FAILED survives restarts

## Phase 9 — Background upload (WorkManager)

* [ ] Wi-Fi constraint, backoff, no duplicates, survives reboot

## V1 success gate (all must pass)

* [ ] Server starts; app connects over same Wi-Fi/Tailscale
* [ ] Pick → upload → file in laptop folder → DB row → app shows Uploaded
* [ ] Restart-safe; offline queues and retries; no duplicate storage
* [ ] README lets you redo setup in 6 months

## Deferred to Track 2 (other users)

* Auto-backup hardening, pairing/auth, mDNS discovery, web dashboard, installer, Play release

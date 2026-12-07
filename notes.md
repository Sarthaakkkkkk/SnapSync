# SnapSync Notes — what we are doing, in simple language

This file explains every step in plain words so you can learn how the project works.

## 2026-09-30 — Before we started (planning)

* **What SnapSync is:** an app + a server. Your phone sends photos, your laptop saves them.
  No Google Photos, no cloud. Just your Wi-Fi (and Tailscale when you are away).
* **Where do photos go?** Two places on your laptop:
  1. A normal folder, e.g. `storage/photos/2026/09/photo.jpg` — this IS the backup.
  2. A database row (a "notebook entry" about the photo: name, size, checksum, date).
  The database is local (your own Postgres), not the internet.
* **What is an APK?** The Android install file. During development Android Studio
  installs it for you automatically; you only handle the `.apk` file manually
  if you want to share/install without Studio.
* **Why build for you first?** Backup must be rock-solid before we make it
  easy for others. Easy setup (auto-find laptop, QR pairing, installer) comes later.
* **Your environment:** Ubuntu 24.04, Python 3.12 (no pip yet — we install it),
  Java 17 OK, Postgres 18 running, Tailscale connected, and a LAN IP assigned
  by your router. Missing: pip, Android Studio/SDK/ADB.
* **Jargon box:**
  * `venv` = an isolated box for Python packages, so projects don't fight.
  * `Uvicorn` = the program that runs our Python server.
  * `endpoint` = one URL the server answers, e.g. `/api/v1/health`.
  * `pytest` = tool that runs automatic checks (tests).
  * `FastAPI` = the Python library we use to build the server.

## Build 1 — Server says "ok" (DONE, verified 2026-09-30)

* **WHAT we built:** `SnapSync/` folder with `server/` (FastAPI: `app/main.py`,
  `app/config.py`), `tests/test_health.py`, `requirements.txt`, `.env.example`,
  `scripts/start_dev.sh|.ps1` + `run_tests.sh|.ps1`, plus `docs/setup.md`,
  `README.md`, `tasks.md`, this file, and `.gitignore`.
* **Env wrinkle:** system Python 3.12 has no `pip` and we have no sudo, so we used
  the existing `uv` tool (`~/.hermes/bin/uv`) to create `.venv` and install packages.
  `docs/setup.md` still documents the standard `pip` path for fresh machines.
* **Code fix during build:** replaced deprecated `@app.on_event("startup")` with a
  modern `lifespan` handler; tests pass warning-free for our own code.
* **Verification (actual outputs):**
  * `pytest -v` → `2 passed` ✅
  * `curl 127.0.0.1:8000/api/v1/health` → `{"status":"ok","service":"SnapSync"}` HTTP 200 ✅
  * `curl <tailscale-ip>:8000/api/v1/health` (Tailscale) → same, HTTP 200 ✅
  * Unknown route → `{"detail":"Not Found"}` HTTP 404 ✅
* **One new thing you learned:** an `endpoint` is just one URL the server answers;
  `/health` is the simplest one — "are you awake?" — and the phone app will call
  exactly this for its Test Connection button.

## Re-verification (2026-10-01) — Phase 1 confirmed solid

* **Tests:** `pytest -v` → `2 passed` again from a clean run. ✅
* **Live server:** started fresh, health returned the exact
  `{"status":"ok","service":"SnapSync"}` (HTTP 200, `application/json`) on
  localhost, LAN (`<laptop-ip>`), AND Tailscale (`<tailscale-ip>`). ✅
* **Error paths:** unknown URL → 404 JSON, POST on health → 405. ✅
* **Bug found + fixed:** our "server started" log line was silently missing
  (logger had no console handler). Added `logging.basicConfig(...)` in `main.py` —
  now the startup line prints. Lesson: logging needs a handler, not just a message.
* **Checks:** `uv pip check` → all 28 packages compatible; `HOST`/`PORT` env
  overrides work; both shell scripts pass syntax check.
* **README:** now has exact fresh-terminal instructions (first-time vs every-time,
  expected outputs, how to stop, stale-port fix).

## Build 2 — Photo upload API + database (DONE, verified 2026-10-01)

* **WHAT:** `POST /api/v1/photos` — send a photo, get back `photo_id`, safe
  `filename`, `checksum`, `size`. Plus a real database (one row per photo) and
  `docs/api.md` + `docs/database.md`. New files: `app/db.py`, `app/models.py`,
  `app/storage.py`, `app/schemas.py`, `tests/test_upload.py`.
* **WHY in plain words:** Build 1 proved "server awake". Build 2 proves "server
  can safely keep photos": only real JPEG/PNG/WEBP (checked by file *content*,
  not the name), nothing too big, evil filenames can't escape their folder,
  and uploading twice stores once (SHA-256 fingerprint = dedupe key).
* **Two bugs found while testing (both fixed):**
  1. Duplicate DB index (`uploaded_at` indexed twice) — tests failed loudly, removed one.
  2. Deprecated `datetime.utcnow()` warning from our model — switched to timezone-aware now.
* **Postgres situation:** it runs, but we can't create the `snapsync` user/DB
  without a sudo password. So the default is a local SQLite *file* (zero setup),
  and Postgres is one `DATABASE_URL` line away — same tables either way, thanks
  to SQLAlchemy. Your `CREATE USER/DATABASE` steps stay in `docs/setup.md` for
  when you run them.
* **Verification (actual outputs):**
  * `pytest` → **14 passed** (was 2). Covers: JPEG/PNG/WEBP ok; `.txt`/`.gif` → 415;
    duplicate → same id + `duplicate:true`, still 1 file; `../../etc/evil.jpg`-style
    names → confined, no escape; missing file → 422; empty → 400; oversize → 413.
  * Live server + `curl`: real 5 KB JPEG/PNG uploaded; same bytes re-sent with a
    different name → same `photo_id`, `duplicate:true`; 30 MB file → 413 with no
    leftovers; traversal filename → sanitized, nothing outside the storage folder.
  * Restart test: killed the server, started again on the same DB → rows intact,
    re-upload returned the SAME `photo_id` (this is the "response lost on Wi-Fi,
    phone retries" scenario — no duplicate).
  * Storage check: photos exist ONLY under `photos/YYYY/MM/`; DB `size`+`checksum`
    recomputed from disk match the row exactly.
* **New jargon:** SHA-256 = fingerprint of exact bytes (same photo → same fingerprint);
  magic bytes = the first bytes of a file that reveal its true type;
  idempotent = doing it twice has the effect of doing it once.
* **Next:** Phase 4 Android app shell (minSdk 29, Compose M3, Home + Settings).
  NEEDS: `sudo apt install python3-pip` if you want plain pip; Android Studio +
  SDK + ADB for the phone half (`docs/setup.md` §8).

## Build 3 — Android app, manual flow (SCAFFOLDED 2026-10-01, needs your Studio + phone)

* **WHAT:** the whole `android/` project: Gradle setup (minSdk 29, SDK 34,
  Compose M3, Retrofit/OkHttp, Coil, DataStore), Home screen (server address,
  Test Connection → `● Connected`, Photo Picker → preview → Upload with
  progress → Uploaded/Failed), Settings screen (server, about). Deliberately
  NOT included: Room queue, WorkManager, auto-backup — those come after the
  manual tap-upload transfer proves reliable.
* **WHY these choices, simply:** Photo Picker = Android's own gallery screen,
  so we need zero storage permissions. Retrofit/OkHttp = the standard uploader.
  Streaming upload body = a 25 MB photo never fills the phone's memory
  (we read from the `content://` URI in chunks — never treat it as a file path).
  DataStore = remembers your server IP between opens. Cleartext HTTP allowed =
  required for `http://` LAN/Tailscale use, documented as local-only.
* **Honest verification status:** this machine has NO Android SDK, so the app is
  **not compiled here**. Verified instead: all 3 XML files parse; project tree
  complete (20 files); URL-normalisation algorithm checked case-by-case
  (one check needed Java-strictness knowledge — `java.net.URI` rejects spaces,
  so the on-device unit test `UrlNormalizeTest` covers it; a Python re-check
  can't replicate that strictness).
* **Two fixes applied while writing (by review):** added missing
  `material-icons-core` dependency (Home/Settings tab icons would not compile
  without it); removed unneeded `testInstrumentationRunner`; added
  `proguard-rules.pro` (referenced by the release build type); added a
  `GetContent` fallback for Android 10/11 phones lacking the Picker backport.
* **Sync fix (2026-10-02):** first Studio sync failed —
  `org.jetbrains.kotlin.plugin.compose:1.9.24` doesn't exist (that plugin is
  Kotlin 2.x-only). Removed it; Compose compiler now set the 1.9.x way via
  `composeOptions { kotlinCompilerExtensionVersion = "1.5.14" }`.
  Lesson: plugin id `org.jetbrains.kotlin.plugin.compose` ⇔ Kotlin ≥ 2.0 only.
* **Run fix (2026-10-02):** AAPT `mipmap/ic_launcher not found` — manual scaffold
  had no launcher icon (Studio's wizard normally generates one). Added adaptive
  icon (`mipmap-anydpi-v26`) + foreground vector + background color.
* **Run fix 2:** `Unresolved reference: SnapSyncTheme` — theme is in package
  `ui.theme`, MainActivity imported it from `ui`. Fixed the import (the
  `@Composable invocations` error was a knock-on effect of the same cause).
* **Toolchain fix:** `Daemon compilation failed: null` = Kotlin 1.9 compiler daemon
  crashing on Studio's newer bundled JDK (no useful message = environment issue,
  not app code). Upgraded project to Kotlin 2.0.21 + Compose BOM 2024.09.00 and
  restored the Compose compiler plugin (which only exists for Kotlin 2.x).
* **What's next = YOU, on your machine** (`docs/android-setup.md` has every step):
  Studio → open `android/` → sync → Make Project → USB debugging → Run ▶ →
  enter `http://<laptop-ip>:8000` → Test Connection → first upload.
  Report the exact on-screen result; then we build the Room queue (Phase 8).

## Sharing (2026-10-10) — zip + Windows guide

* **WHAT:** `/tmp/SnapSync.zip` (107 KB, 100 files) — full project, verified to
  contain NO `.venv`, caches, `.db`, `.env`, builds, APKs, or photos.
  Plus `docs/windows-setup.md`: Git/Python/Studio install, first server start,
  firewall rule, IP lookup, app install, first upload, everyday restart.
* **WHY it matters:** the other laptop needs nothing pre-installed; SQLite default
  means zero database setup there. Copy zip → follow the doc → uploading.

## Sharing refresh (2026-10-30) — Build 4 zip

* **WHAT:** `SnapSync.zip` (118 KB, 87 files) — rebuilt after
  Build 4: includes `/api/v1/files` (any file type, 1 GiB), the Gradle 9.5.0
  wrapper pin, two-button Android app, and the refreshed `docs/windows-setup.md`
  (curl smoke test for /files, Gradle sync note, new troubleshooting rows).
  Verified: NO `.venv`, `__pycache__`, `.pytest_cache`, `.db`, `.env`,
  `storage/`, `.gradle/`, `local.properties`, builds, or APKs; all scripts,
  wrapper jar, and `.env.example` present.
* **To use on the Windows laptop:** copy the zip → Extract All → follow
  `SnapSync\docs\windows-setup.md` top to bottom (install Git/Python/Studio →
  start server → firewall → open `android/` in Studio → Run ▶ → upload).

## Build 4 — Upload ANY file type (server verified 2026-10-29)

* **WHAT:** `POST /api/v1/files` — accepts everything (videos, exe, zip, PDF,
  photos…), 1 GiB streaming cap, stored in a NEW `storage/files/YYYY/MM/` tree
  with a NEW `files` table. The old `POST /api/v1/photos` is untouched (still
  images-only, 25 MiB). New files: `tests/test_files.py`; changed: `config.py`
  (FILES_DIR, MAX_FILE_SIZE), `storage.py` (`store_any_stream`), `models.py`
  (`FileRecord`), `schemas.py`, `main.py`, `.env.example`, and the Android app.
* **WHY in plain words:** before, the server only trusted "real" images (it
  checked the file's first bytes, like checking a passport). Now the generic
  endpoint trusts anything — you asked to back up videos and other files too.
  The photo endpoint keeps its strict check so nothing existing breaks.
  Files go in their own folder + own table so your old photos don't need to
  move or change (zero migration, zero risk).
* **How safety is kept without a type check:** the risky parts were never the
  file type — they were the filename (evil paths like `../../etc/x`) and huge
  uploads filling the disk. Both are still blocked: names are reduced to a
  server-generated `date_checksum.ext` inside the storage root (path checked
  after resolving), extension allowed only if alphanumeric ≤10 chars, and the
  stream aborts the moment it passes the 1 GiB cap (temp file deleted, nothing
  left behind).
* **Dedupe is per endpoint:** SHA-256 uniqueness lives inside each table. The
  same photo sent to `/photos` and `/files` = one copy in each tree (by design;
  the two endpoints are independent).
* **Android:** two buttons now — **Photo/Video** (system Photo Picker, images +
  videos) and **Browse files** (SAF OpenDocument, literally any type). Both
  upload through `/files`. Progress and result now show B/KB/MB/GB and the
  content type. Non-image/video files show a "preview not available" line
  instead of a broken image.
* **Verification (actual outputs):** `pytest -v` → **27 passed** (was 14).
  New coverage: JPEG+MP4+EXE+ZIP+GIF accepted; unknown extension ok; duplicate
  = same id + one file; traversal names confined; empty/missing/oversize
  400/422/413 with nothing left on disk; `/photos` regression — GIF/EXE/MP4
  still 415; same bytes to both endpoints stored once in each tree.
* **What's next = YOU, in Android Studio:** sync + Make Project, Run ▶ on the
  phone, then try: Photo/Video button with a camera video, Browse files with
  an exe or zip. Report results; then Room queue (Phase 8).
* **Sync fix (2026-10-29):** Studio bumped AGP to 8.13.2 but the wrapper was
  Gradle 9.8.0 → sync died with "Plugin 'com.android.internal.application'
  relies on 'org.gradle.api.problems.internal.InternalProblems', a Gradle
  internal API that was removed in Gradle 9.6.0". Root cause: AGP 8.x (ALL of
  them) uses that internal API; only AGP 9.x stopped. Fix chosen (Gradle's own
  documented fallback): pinned the wrapper to **Gradle 9.5.0** — the last
  version before the removal — keeping AGP 8.13.2. The alternative (AGP 9.x)
  is a bigger migration (built-in Kotlin, Kotlin ≥ 2.2) for later.
  Lesson: AGP 8.x ⇔ Gradle ≤ 9.5; AGP 9.x ⇔ Gradle ≥ 9.6.

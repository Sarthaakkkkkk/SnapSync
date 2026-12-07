# START — how to install, start, and run SnapSync (Track 1: your setup)

> Plain-language companion to `README.md` (commands) and `docs/setup.md` (one-time setup).
> Rule of the project: if you do X, then Y happens — this file explains those cause → effect links.

## 1. The two halves (what runs where)

| Half | Where | What it is | If it is NOT running, then... |
|---|---|---|---|
| Server | Laptop | Python/FastAPI (`uvicorn`) — receives and stores photos | App shows "Server unreachable"; uploads queue as FAILED/PENDING |
| App | Phone | SnapSync APK — picks photos, uploads, tracks queue | Nothing uploads; laptop keeps serving (nothing breaks) |

Effect chain: **server down → uploads wait on the phone → server up → WorkManager retries automatically.** Nothing is lost.

## 2. Install the server (one time per laptop)

```bash
cd "<path-to>/SnapSync/server"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env
```

* If you do `pip install` WITHOUT activating `.venv` → packages land in system Python → server later fails with `No module named fastapi`. Fix: activate first, reinstall.
* If you skip `cp .env.example .env` → server still starts (built-in defaults), but you get default DB password/storage paths. Fine for testing, configure for real use.

## 3. Install Postgres stuff (one time, Track 1)

```bash
pg_isready   # expect: accepting connections. If not: sudo service postgresql start
sudo -u postgres psql -c "CREATE USER snapsync WITH PASSWORD 'change-me';"
sudo -u postgres psql -c "CREATE DATABASE snapsync OWNER snapsync;"
sudo -u postgres psql -c "CREATE DATABASE snapsync_test OWNER snapsync;"
```

* If Postgres is down when the server runs → uploads fail with HTTP 500 + log line, NO half-files left behind. Start Postgres → retry works.
* If you do nothing here → Phase 1 health check still works (it needs no DB).

## 4. Install the app on your phone (Phase 4+, one time)

1. Phone: tap Build number 7× → enable **USB debugging** → plug into laptop → allow.
2. Laptop: open `SnapSync/android` in Android Studio → press **Run ▶**.
3. Effect: Studio builds a debug APK and installs it — you never touch the `.apk` file.
4. Manual alternative: `Build → Build APK(s)` → copy `app-debug.apk` to phone → tap to install (allow "unknown apps" once).

## 5. Start everything (every day, exact order)

```bash
# Terminal 1 — laptop server (leave running):
cd "<path-to>/SnapSync/server"
source .venv/bin/activate
./scripts/start_dev.sh
# expect: Uvicorn running on http://0.0.0.0:8000 + "[snapsync] SnapSync server started"
```

Then phone: **same Wi-Fi** (or Tailscale on both) → open SnapSync → server
`http://<laptop-ip>:8000` → **Test Connection** → ● Connected.

* If Test Connection says "Timed out" → server terminal not running, wrong IP, firewall, or different Wi-Fi. Work through that list in order.
* If it says "Connected" → upload path is proven end-to-end for the health endpoint.

## 6. Upload your first file (what happens step by step)

1. Tap **Photo/Video** (system gallery picker) or **Browse files** (any type:
   exe, zip, PDF, video…). NOT our own gallery — Android's own screens open.
   If nothing opens → permission denied → allow in system Settings.
2. Pick one item → preview appears (images/videos show a thumbnail; other
   types show a "preview not available" line) → **Upload to PC**.
3. Status runs PENDING → UPLOADING (progress %) → UPLOADED.
4. Effect on laptop: file appears in `storage/files/YYYY/MM/<safe-name>.<ext>`
   + one DB row. Photos sent via the old photo path land in
   `storage/photos/YYYY/MM/` instead. Try it from the laptop itself first
   (no phone needed):
   `curl -F "file=@any-file.mp4" http://127.0.0.1:8000/api/v1/files`
   → `{"success":true,"file_id":"...","duplicate":false,...}`. Full contract: `docs/api.md`.
5. Verify: `curl http://127.0.0.1:8000/api/v1/health` on laptop + check the folder + DB row.

Cause → effect reference:

| You do | Then this happens | If it fails, it means |
|---|---|---|
| Upload with Wi-Fi on | File + DB row on laptop, status UPLOADED | See phone error text (never a generic "something went wrong") |
| Upload with Wi-Fi off / server down | Status FAILED, entry stays in queue | Normal — reconnect and it retries by itself |
| Upload the SAME file twice | Second upload returns existing record, no second copy (SHA-256 dedupe) | — (this is the designed behavior) |
| Delete an item from phone | Laptop copy STAYS (backup-first, never destructive sync) | — |
| Restart phone or server | Queue (phone) and files+DB (laptop) survive; retries resume | If a status looks stuck, reopen the app to reschedule workers |
| Upload a >1 GiB file | Server rejects with a clear 413 error | Split it, or raise `MAX_FILE_SIZE` in `.env` |

## 7. Stop / reboot behavior

* Stop server: `CTRL+C` in its terminal. Effect: new uploads fail fast with a clear error; queued items wait.
* Laptop reboot: Postgres + server do NOT autostart (Track 1). After reboot: `pg_isready` (start Postgres if needed) → start server (step 5) → open app → confirm Connected.
* Phone reboot: WorkManager re-schedules queued uploads automatically.

## 8. Where things live (so you never lose them)

* Photos: `<server>/storage/photos/YYYY/MM/` — back THIS folder up.
* Other files (videos, exe, zip…): `<server>/storage/files/YYYY/MM/` — back THIS too.
* Metadata: Postgres DB `snapsync` (+ `snapsync_test` for tests) — back up with `pg_dump snapsync`.
* Phone queue: inside the app's Room database — survives app restarts, deleted only if you uninstall the app.
* Secrets: `.env` (git-ignored, never committed). Lose it → recreate from `.env.example`.

## 9. Do NOT do these (common ways to break it)

* Do NOT port-forward port 8000 to the internet (V1 API has no auth yet).
* Do NOT rename/move files inside `storage/photos/` by hand — DB paths would go stale.
* Do NOT commit `.env`, `.venv`, `*.db`, `storage/`, or APKs to git (already in `.gitignore`).
* Do NOT delete phone photos expecting laptop copies to vanish (they won't — by design).

# SnapSync on Windows — setup from zero (for another laptop)

> Give this file + `SnapSync.zip` to the other person. They need NO prior setup.
> Time needed: ~30–60 min first time (mostly downloads). Afterwards: 1 command.

## 0. What they need

* A Windows 10/11 laptop (this is where photos & files will be stored).
* An Android phone. Phone + laptop on the **same Wi-Fi**.
* Internet for the one-time downloads.

## 1. Install the tools (one time)

1. **Git for Windows** — https://git-scm.com/download/win → install with defaults.
   Check: open PowerShell, run `git --version`.
2. **Python 3.12** — https://www.python.org/downloads/ → download 3.12 →
   **tick “Add python.exe to PATH”** during install (important!).
   Check: new PowerShell → `python --version` → `Python 3.12.x`.
3. **Android Studio** (only needed for the phone app part) —
   https://developer.android.com/studio → install → run once →
   setup wizard installs the SDK. Then SDK Manager → install **Android 14 (API 34)**.

## 2. Unpack the project

1. Copy `SnapSync.zip` to the laptop, e.g. `Documents\`.
2. Right-click → **Extract All** → you get a `SnapSync\` folder.
3. Everything below runs inside `SnapSync\server` unless stated.

## 3. Start the server (first time)

Open PowerShell **in the `server` folder** (Shift + right-click → Open PowerShell here),
then run each line:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
.\scripts\start_dev.ps1
```

* If `Activate.ps1` is blocked (“running scripts is disabled”):
  run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then retry.
* Expected: `Uvicorn running on http://0.0.0.0:8000` + a
  `[snapsync] SnapSync server started` line. Leave this window open.
* No database setup needed — it uses a local file (`snapsync.db`) automatically.

Verify in a browser: http://127.0.0.1:8000/api/v1/health →
`{"status":"ok","service":"SnapSync"}`.

Optional smoke test — upload any file (video, exe, zip…) from PowerShell:

```powershell
curl.exe -F "file=@C:\Windows\notepad.exe" http://127.0.0.1:8000/api/v1/files
```

Expected JSON with `"success":true` and a `file_id`; the file lands in
`server\storage\files\<YYYY>\<MM>\`. (Small files only for this test — the
server accepts up to 1 GiB per file.)

## 4. Allow the phone through the firewall (one time)

1. Find the laptop IP: PowerShell → `ipconfig` → look under the Wi-Fi adapter
   for **IPv4 Address**, e.g. `192.168.1.10`.
2. Windows Security → Firewall & network protection → **Allow an app through firewall** →
   find Python / add port `8000` TCP. Quick PowerShell (admin) alternative:
   `New-NetFirewallRule -DisplayName SnapSync -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow`.
3. On the phone's browser, open `http://<that-IP>:8000/api/v1/health` —
   same JSON = network path proven before touching the app.

## 5. Install the app on the phone (one time)

1. Phone: tap **Build number 7×** → Developer options → **USB debugging ON** →
   plug into laptop → **Allow**.
2. Android Studio → Open → the `SnapSync\android` folder → wait for Gradle sync
   (first sync downloads Gradle 9.5.0 + Android build tools — several minutes,
   needs internet; JDK 17 must be selected in Settings → Build Tools → Gradle → Gradle JDK).
3. Device dropdown → their phone → **Run ▶**. The SnapSync app installs and opens.
4. In the app: server address `http://<laptop-IP>:8000` → **Test Connection** →
   `● Connected` → **Photo/Video** (gallery) or **Browse files** (any type) →
   pick → **Upload to PC** → Uploaded ✓.
5. On the laptop: the file is in `server\storage\files\<YYYY>\<MM>\`.

## 6. Everyday start (after reboot) — 1 command + app

Laptop (PowerShell in `server` folder):

```powershell
.\.venv\Scripts\Activate.ps1
.\scripts\start_dev.ps1
```

Phone: open SnapSync → confirm Connected → upload. Done.

## 7. If something breaks

| Symptom | Fix |
|---|---|
| `python` not recognized | Reinstall Python WITH “Add to PATH”, new PowerShell window |
| Script execution disabled | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Phone browser can't reach server | Same Wi-Fi? Server window open? Firewall rule added? Right IP (`ipconfig`)? |
| App Test Connection fails | Same list — the app shows the specific cause |
| Port 8000 busy | Close the old server window, or `netstat -ano \| findstr :8000` → `taskkill /PID <n> /F` |
| Gradle sync fails in Studio | Internet? JDK 17 selected? File → Sync Project with Gradle Files; more help: `docs\android-setup.md` §8 |
| Photos “disappear” | They don't — check `server\storage\photos\` (photos) and `server\storage\files\` (videos/exe/etc). Back up both folders. |

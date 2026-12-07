# SnapSync Setup — beginner-friendly guide (Ubuntu + Track 1 personal build)

This guide takes a fresh machine to a running SnapSync server. Read top to bottom once.

## 0. What you need (big picture)

* A laptop (this guide: Ubuntu 24.04) that will run the server and store photos.
* Your Android phone (app comes in Phase 4+; server works without it).
* Both on the same Wi-Fi — or both on your Tailscale network for remote.
* Jargon: `venv` = isolated Python package box; `Uvicorn` = runs the server;
  `endpoint` = one URL the server answers; `ADB` = talks to your phone from PC.

## 1. Git

Check: `git --version`. Ubuntu usually has it. If missing:

```bash
sudo apt update && sudo apt install -y git
```

## 2. Python + pip + venv

Check: `python3 --version` (need 3.10+; we use 3.12).

Install pip and venv support:

```bash
sudo apt update && sudo apt install -y python3-pip python3-venv
python3 -m pip --version   # should now print a version
```

## 3. Project checkout

```bash
git clone <your-repo-url>   # or copy the SnapSync folder
cd SnapSync/server
```

## 4. Create and activate the virtual environment (do this once per machine)

```bash
python3 -m venv .venv
source .venv/bin/activate   # prompt now starts with (.venv)
pip install -r requirements.txt
```

Every new terminal: run `source .venv/bin/activate` again before server/test commands.
Windows (later): `.venv\Scripts\activate` then `pip install -r requirements.txt`.

## 5. Configuration

```bash
cp .env.example .env
```

Open `.env` and check `HOST`, `PORT`, `DATABASE_URL`, `STORAGE_DIR`.
Defaults work for Track 1. Never commit `.env` (it is git-ignored).

## 6. Postgres (Track 1 metadata database)

Check it is running: `pg_isready` → expect `accepting connections`.
Create database + user once:

```bash
sudo -u postgres psql -c "CREATE USER snapsync WITH PASSWORD 'change-me';"
sudo -u postgres psql -c "CREATE DATABASE snapsync OWNER snapsync;"
sudo -u postgres psql -c "CREATE DATABASE snapsync_test OWNER snapsync;"
```

Put the connection string in `.env` as `DATABASE_URL`
(e.g. `postgresql+psycopg://snapsync:change-me@localhost:5432/snapsync`).
Phase 1 runs without the DB; Phases 2–3 need it.

## 7. JDK (for Android later — already OK on this machine)

Check: `java -version` (need 17+ for modern Android Gradle Plugin).
Ubuntu: `sudo apt install -y openjdk-17-jdk`. You do NOT need a separate Gradle
install — Android Studio uses the Gradle Wrapper (`gradlew`).

## 8. Android Studio + SDK + ADB (needed from Phase 4, not for the server)

1. Download Android Studio (Hedgehog or newer) from developer.android.com/studio.
2. Extract and run `studio.sh`; the setup wizard installs the SDK to `~/Android/Sdk`.
3. Open `SnapSync/android` in Studio; let it sync Gradle.
4. Phone: Settings → About → tap Build number 7× → Developer options → enable USB debugging.
5. Plug in via USB → allow debugging → check with `adb devices`.
6. Press Run ▶ in Studio to install the debug APK automatically.

## 9. Networking / firewall

* Same Wi-Fi: allow inbound 8000 if `ufw` is enabled: `sudo ufw allow 8000/tcp`.
* Find laptop IP: `ip addr | grep "inet 192"` (e.g. `192.168.1.10`).
  Windows: `ipconfig`; macOS: `ipconfig getifaddr en0`.
* Tailscale (your remote path): both nodes online → use `http://<tailscale-ip>:8000`
  (find it with `tailscale ip -4` on the laptop). No router changes needed.
* Scope: LAN + your Tailnet only. Do NOT port-forward to the internet (unauthenticated API in V1).

## 10. How to start SnapSync from zero

Laptop:

1. Open terminal.
2. `cd SnapSync/server`
3. `source .venv/bin/activate`
4. `pg_isready` (Postgres up?)
5. Start server: `./scripts/start_dev.sh` (or `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`)
6. Test: `curl http://127.0.0.1:8000/api/v1/health` → `{"status":"ok","service":"SnapSync"}`

Phone (Phase 4+):

1. Same Wi-Fi (or Tailscale on).
2. Open SnapSync → enter `http://<laptop-ip>:8000` → Test Connection → ● Connected.
3. Photo/Video or Browse files → pick → Upload to PC → verify on laptop.

## 11. Running tests

```bash
cd SnapSync/server
source .venv/bin/activate
./scripts/run_tests.sh   # or: python -m pytest -v
```

## 12. Troubleshooting (first aid)

* `pip: command not found` → install `python3-pip` (step 2), or use `python3 -m pip`.
* `No module named fastapi` → venv not activated or `pip install -r requirements.txt` not run.
* `Address already in use` → something else is on 8000: `lsof -i :8000`, stop it or use `--port 8001`.
* `curl: Failed to connect` → server not running, wrong IP/port, firewall, or phone on different Wi-Fi.
* `pg_isready: no response` → `sudo service postgresql start`.

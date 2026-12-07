# Android setup — open, sync, install on your phone, first upload

> Build 4 scope: server URL config, Test Connection, two pickers (Photo/Video
> via the system Photo Picker, any file via SAF Browse files), manual upload
> to POST /api/v1/files (no type whitelist, 1 GiB cap).
> No background backup yet. First Gradle sync + compile happens on YOUR machine
> (the dev environment has no Android SDK) — fix any reported errors there.

## 1. Install Android Studio (one time)

1. Download Android Studio (Hedgehog or newer) from developer.android.com/studio.
2. Extract, run `studio.sh`, complete the setup wizard (installs SDK to `~/Android/Sdk`).
3. In Studio: Settings → Appearance → System Settings → Android SDK → SDK Platforms:
   install **Android 14 (API 34)**. SDK Tools tab: **Android SDK Build-Tools**,
   **Platform-Tools** (ADB), **Android Emulator** (optional).

## 2. Open + sync the project

1. Studio → **Open** → select the `SnapSync/android` folder → **OK** → Trust Project.
2. Wait for **Gradle sync** (bottom bar). First sync downloads Gradle 9.5.0, AGP
   8.13.2, Kotlin 2.0.21, Compose BOM deps — needs internet, takes several minutes.
   (Gradle is pinned to 9.5.0 on purpose: AGP 8.x is incompatible with Gradle
   9.6+ — see the "InternalProblems" sync error if you bump the wrapper.)
3. If sync fails: check the Build output, verify JDK 17 is selected
   (Settings → Build Tools → Gradle → Gradle JDK = 17), then
   **File → Sync Project with Gradle Files**.
4. Build → **Make Project**. Fix any red errors before continuing.

## 3. Connect your physical phone

1. Phone: Settings → About phone → tap **Build number 7 times** → enter PIN.
2. Settings → System → **Developer options** → enable **USB debugging**.
3. Plug phone into laptop via USB → on the phone tap **Allow USB debugging**
   (check "Always allow from this computer").
4. Verify on laptop: `~/Android/Sdk/platform-tools/adb devices` → your device
   listed as `device` (not `unauthorized`).

## 4. Find your laptop IP

* Ubuntu: `ip addr | grep "inet 192"` → e.g. `192.168.1.10`.
* Windows: `ipconfig` → IPv4 Address under your Wi-Fi adapter.
* macOS: `ipconfig getifaddr en0`.
* Tailscale (away from home): `tailscale ip -4` on the laptop (e.g. `<tailscale-ip>`).
* Phone + laptop must share the same Wi-Fi, OR both be on Tailscale.

## 5. Install + run (first time)

1. Start the backend first (fresh terminal):
   `cd SnapSync/server && source .venv/bin/activate && ./scripts/start_dev.sh`
2. Studio toolbar: select your **phone** in the device dropdown (not an emulator).
3. Press **Run ▶** (Shift+F10). Studio builds `app-debug.apk` and installs it.
4. The app **SnapSync** opens on your phone.
5. Manual APK path (no Studio): Build → Build APK(s) →
   `android/app/build/outputs/apk/debug/app-debug.apk` → copy to phone →
   `adb install app-debug.apk` (or tap the file on the phone).

## 6. Configure + first upload (REQUIRES PHYSICAL DEVICE TEST)

1. Open SnapSync → server field shows default → replace with
   `http://<laptop-ip>:8000` (e.g. `http://192.168.1.10:8000`).
2. **[Test Connection]** → expect `● Connected`.
   If not: server terminal running? Same Wi-Fi? Firewall (`sudo ufw allow 8000/tcp`)?
   The app shows the specific cause (unknown host / refused / timed out).
3. **[Photo/Video]** → system Photo Picker → choose an image or video, OR
   **[Browse files]** → system file picker → choose literally anything
   (exe, zip, PDF…) → preview appears (or "preview not available" for non-media).
4. **[Upload to PC]** → progress (KB/MB/GB) → **Uploaded ✓** with filename,
   size, type, checksum.
5. On laptop: `ls storage/files/<YYYY>/<MM>/` → file present.
   `curl` the same bytes again → `duplicate: true`, same `file_id`.
6. Report back: Connected? Uploaded? Exact error text if anything failed.

## 7. Everyday use afterwards

Laptop: start server (§5 step 1). Phone: open app → Connected → pick
(Photo/Video or Browse files) → Upload.
Server port busy? `lsof -i :8000` → `kill <PID>`.

## 8. Troubleshooting

| Symptom | Cause → fix |
|---|---|
| Gradle sync fails | No internet / wrong JDK → JDK 17, retry sync |
| `adb devices` empty | Cable/charging-only mode → use data cable, allow debugging |
| `unauthorized` | Re-plug, accept the on-phone prompt |
| Test Connection: unknown host | Typo in IP → recheck §4 |
| connection refused | Server not running / wrong port |
| timed out | Different Wi-Fi, firewall, or laptop asleep |
| Picker doesn't open | OS without Photo Picker backport → Browse files (SAF) still works |
| Upload 413 | File over `MAX_FILE_SIZE` (default 1 GiB) — see `docs/api.md` |

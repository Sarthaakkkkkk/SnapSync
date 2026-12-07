# SnapSync Android app — Build 4 (manual upload of any file type, no background work yet).
# Open this folder (android/) in Android Studio Hedgehog or newer and press Sync.
# minSdk 29 (Android 10) · target/compile 34 · Kotlin · Compose Material 3.
# Two pickers: Photo/Video (system Photo Picker) + Browse files (SAF, any type).
# Uploads go to POST /api/v1/files (no type whitelist, 1 GiB cap server-side).

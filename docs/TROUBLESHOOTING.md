# Troubleshooting

## Wine / Windows applications

- **"Wine is not installed"** – Install via your package manager (`wine`, `wine64`, `winetricks`). On Ubuntu/Mint: `sudo apt install wine`. Then restart UAR.
- **Installer starts but application does not appear** – Some installers put shortcuts only inside the Wine prefix. Launch the original installer path from the library again or browse the prefix for the `.exe`.
- **Missing DLLs** – Use `winetricks` inside the prefix: `WINEPREFIX=~/.local/share/universal-app-runner/wine-prefixes/<id> winetricks <verb>`.
- **32-bit vs 64-bit** – Change default architecture in Settings, or create a new prefix with the required arch.

## Waydroid / Android

- **"Waydroid is not installed"** – Install the package for your distribution (UAR offers this when you open an APK). Then do the one-time setup below.
- **"Waydroid is installed but not initialised yet"** – The package is there but Android itself is not set up. Run `sudo waydroid init` (downloads the Android images; needs a Wayland session and a compatible kernel with binder), then `waydroid session start`.
- **"Waydroid session is stopped"** – UAR already tried `waydroid session start` once. Try it in a terminal to see the real error; on some systems a reboot or binder kernel modules are required. Check with `waydroid status` (Session and Container should both say `RUNNING`).
- **APK installation failed** – UAR shows Waydroid's own error (for example `INSTALL_FAILED_...`). Common causes: the app needs Google Play Services, native ARM code, or a newer Android version than your Waydroid image.
- **APK installs but will not launch / package unknown** – UAR opens the full Android UI as a fallback and says so. Use **Refresh Android apps** in the library to import the app by its real package name from `waydroid app list`.
- **`.xapk` / `.apks` refused** – These are split packages; `waydroid app install` only accepts a single `.apk`. Extract the base APK or install from an app store inside Waydroid.

## Darling / macOS

Darling is experimental. Most `.dmg` / `.pkg` / App Store apps will not work. UAR reports this clearly rather than claiming success.

## Desktop entries missing

Run `update-desktop-database ~/.local/share/applications` after installing apps. Ensure the files under `~/.local/share/applications/uar-*.desktop` exist.

## Logs

Application state and logs live under `~/.local/state/universal-app-runner/` and `~/.local/share/universal-app-runner/`.

# Troubleshooting

## Wine / Windows applications

- **"Wine is not installed"** – Install via your package manager (`wine`, `wine64`, `winetricks`). On Ubuntu/Mint: `sudo apt install wine`. Then restart UAR.
- **Installer starts but application does not appear** – Some installers put shortcuts only inside the Wine prefix. Launch the original installer path from the library again or browse the prefix for the `.exe`.
- **Missing DLLs** – Use `winetricks` inside the prefix: `WINEPREFIX=~/.local/share/universal-app-runner/wine-prefixes/<id> winetricks <verb>`.
- **32-bit vs 64-bit** – Change default architecture in Settings, or create a new prefix with the required arch.

## Waydroid / Android

- **Waydroid not found** – Install the package for your distribution. Initial setup usually requires `sudo waydroid init`.
- **Container not running** – `waydroid session start`. On some systems a full reboot or kernel modules (binder) are required.
- **APK installs but will not launch** – Check `waydroid app list` for the real package name and update the launch command in UAR if needed. Apps that need Google Play Services often fail.

## Darling / macOS

Darling is experimental. Most `.dmg` / `.pkg` / App Store apps will not work. UAR reports this clearly rather than claiming success.

## Desktop entries missing

Run `update-desktop-database ~/.local/share/applications` after installing apps. Ensure the files under `~/.local/share/applications/uar-*.desktop` exist.

## Logs

Application state and logs live under `~/.local/state/universal-app-runner/` and `~/.local/share/universal-app-runner/`.

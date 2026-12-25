# Universal App Runner (UAR)

**Unified compatibility and application management platform for Linux.**

Universal App Runner lets you install and launch applications made for other operating systems without manually configuring compatibility layers.

## Vision

- Download an installer (`.exe`, `.msi`, `.apk`, `.dmg`, etc.)
- Double-click or drop it into UAR
- UAR detects the format, selects the right backend, handles installation and configuration
- The app appears in your UAR library **and** the Linux application menu
- Launch it like a native Linux application

## Supported Formats

| Platform | Formats | Backend | Status |
|----------|---------|---------|--------|
| Windows | `.exe`, `.msi` | Wine (primary), Proton (optional) | Implemented |
| Android | `.apk` (`.xapk`/`.apks` split packages are refused with an explanation) | Waydroid | Implemented: install, list, launch and uninstall by package name, full-Android-UI fallback (requires an initialised Waydroid) |
| macOS | `.app`, `.dmg`, `.pkg` | Darling | Detection + limitations clearly shown (Darling is incomplete) |

**Honesty note:** Not every Windows, Android or macOS application will work. UAR makes the process as seamless as possible and clearly reports what is and is not supported.

## Features

- Clean, modern GTK3 interface (light/dark/system themes)
- Automatic installer format detection
- Isolated Wine prefixes per Windows application
- Desktop integration (`.desktop` files, icons, menu entries)
- Persistent application library (SQLite)
- Backend status detection and guided setup (including distinct Waydroid not-installed / not-initialised / session-stopped states)
- Android apps imported from Waydroid by package name ("Refresh Android apps")
- Distribution-aware dependency installation (APT, DNF, Pacman)
- Low resource usage – suitable for older machines
- AppImage and Debian package releases

## Installation

### AppImage (recommended for most users)

1. Download the AppImage for your architecture from [Releases](https://github.com/yoshi507/universal-app-runner/releases) — `Universal-App-Runner-<version>-x86_64.AppImage`, or `...-aarch64.AppImage` on ARM64 / Raspberry Pi (64-bit OS)
2. Make it executable: `chmod +x Universal-App-Runner-*.AppImage`
3. Run it: `./Universal-App-Runner-*.AppImage`

### Debian / Ubuntu / Linux Mint / Pop!_OS

```bash
sudo dpkg -i universal-app-runner_*.deb
sudo apt-get install -f   # if needed for dependencies
```

The `.deb` only pulls in UAR’s runtime (Python + GTK). It does **not** install Wine, Waydroid or Darling automatically. UAR is pure Python, so the `.deb` is `Architecture: all` — the **same file installs on x86_64 and ARM64** (Raspberry Pi).

### From source

```bash
git clone https://github.com/yoshi507/universal-app-runner.git
cd universal-app-runner
# System packages (Ubuntu/Debian/Mint):
sudo apt install python3-gi gir1.2-gtk-3.0 libgtk-3-0
python3 -m src.main
```

## Requirements

**Installed with UAR (the .deb):**
- Linux (x86_64 or ARM64 / Raspberry Pi)
- Python 3.10+
- GTK 3 / PyGObject

**Compatibility backends are optional and installed on demand:**
- Windows apps (`.exe` / `.msi`) → UAR offers to install **Wine** if missing
- Android apps (`.apk` / …) → UAR offers to install **Waydroid** if missing (kernel/session requirements apply)
- macOS apps (`.dmg` / `.pkg` / `.app`) → UAR offers **Darling** guidance with an experimental-compatibility warning

UAR never hard-depends on Wine, Waydroid or Darling. Opening a matching installer triggers a clear offer (with admin prompt when packages can be installed via your distro).

## Quick Start

1. Launch Universal App Runner
2. Go to **Install** or drag an installer onto the window
3. Confirm the detected format and backend
4. If the backend is missing, accept the install offer (or follow the guidance shown)
5. Launch the application from **My Applications** or your desktop menu

## Documentation

- [User Guide](docs/USER_GUIDE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Developer Documentation](docs/DEVELOPER.md)
- [Backend Details](docs/BACKENDS.md)

## Limitations

- **On ARM64 (Raspberry Pi):** UAR itself runs natively. Waydroid is
  the best fit — Android apps are usually ARM-native. Wine on ARM64
  runs ARM Windows binaries; ordinary x86 Windows apps need an
  emulator layer (e.g. box64) which UAR does not bundle, so most
  `.exe`s will not run on a Pi. Darling targets x86 macOS apps and
  does not run them on ARM64.

- Darling does not provide complete macOS compatibility. Many apps will not run.
- Waydroid requires specific kernel modules and a supported session.
- Wine application compatibility varies widely.
- UAR never claims success for unsupported formats or failed installations.

## Licence

MIT Licence – see [LICENSE](LICENSE).

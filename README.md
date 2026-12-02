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
| Android | `.apk`, `.xapk`, `.apks` | Waydroid | Detection + setup guidance (full install requires Waydroid) |
| macOS | `.app`, `.dmg`, `.pkg` | Darling | Detection + limitations clearly shown (Darling is incomplete) |

**Honesty note:** Not every Windows, Android or macOS application will work. UAR makes the process as seamless as possible and clearly reports what is and is not supported.

## Features

- Clean, modern GTK3 interface (light/dark/system themes)
- Automatic installer format detection
- Isolated Wine prefixes per Windows application
- Desktop integration (`.desktop` files, icons, menu entries)
- Persistent application library (SQLite)
- Backend status detection and guided setup
- Distribution-aware dependency installation (APT, DNF, Pacman)
- Low resource usage – suitable for older machines
- AppImage and Debian package releases

## Installation

### From source (recommended while packages are finalized)

```bash
git clone https://github.com/yoshi507/universal-app-runner.git
cd universal-app-runner
# System packages (Ubuntu/Debian/Mint):
sudo apt install python3-gi gir1.2-gtk-3.0 libgtk-3-0
python3 -m src.main
```

### Packaging scripts

```bash
./packaging/build_deb.sh 1.0.0
./packaging/build_appimage.sh 1.0.0
```

## Requirements

- Linux (x86_64)
- Python 3.10+
- GTK 3 + PyGObject
- For Windows apps: Wine
- For Android apps: Waydroid
- For macOS apps: Darling (experimental)

## Quick Start

1. Launch Universal App Runner
2. Go to **Install** or drag an installer onto the window
3. Confirm the detected format and backend
4. Follow any setup prompts for missing backends
5. Launch the application from **My Applications** or your desktop menu

## Documentation

- [User Guide](docs/USER_GUIDE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Developer Documentation](docs/DEVELOPER.md)
- [Backend Details](docs/BACKENDS.md)

## Limitations

- Darling does not provide complete macOS compatibility. Many apps will not run.
- Waydroid requires specific kernel modules and a supported session.
- Wine application compatibility varies widely.
- UAR never claims success for unsupported formats or failed installations.

## Licence

MIT Licence – see [LICENSE](LICENSE).

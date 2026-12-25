# Changelog

## [1.1.1] – 2026-12-25

### Added
- Linux ARM64 support (Raspberry Pi / arm64 Debian/Ubuntu). UAR is
  pure Python/GTK, so the `.deb` is now correctly
  `Architecture: all` (was mislabelled `amd64`) and the same file
  installs on both architectures.
- Per-architecture AppImages (`x86_64` and `aarch64`), built on
  native runners; tests run in CI on x86_64 and arm64, and package
  architecture is asserted in CI.
- Honest ARM64 backend notes: Waydroid/Android is ARM-native;
  Wine on ARM64 only runs ARM Windows binaries (x86 `.exe`s need
  emulation like box64, not bundled); Darling/x86 macOS apps do
  not run on ARM64.
- Release CI fixed to actually trigger on version tags and publish
  both architectures' packages. Not yet hardware-tested on a Pi.

## [1.1.0] – 2026-12-12

### Added
- Real Waydroid Android support: APK install (`waydroid app install`),
  installed-app listing (`waydroid app list`, parsed by package name),
  launch and uninstall by package name (`waydroid app launch` /
  `waydroid app remove`), and a `waydroid show-full-ui` fallback.
- The Android package name is now identified by diffing the app list
  before/after install and stored on the library record; display names
  are never used as launch targets. Legacy records are resolved against
  the real app list, and "Refresh Android apps" imports/repairs records
  by package name.
- Distinct, honest Waydroid errors: not installed, installed but not
  initialised (`sudo waydroid init` still needed), session stopped
  (UAR tries `waydroid session start` once), status unknown, split
  `.xapk`/`.apks` packages refused with an explanation, and install /
  uninstall failures reporting Waydroid's own stderr. Uninstall is
  verified against the app list and a failed uninstall no longer
  silently drops the library record.
- "Open Android UI" and "Refresh Android apps" actions in the library
  and Compatibility tab; package names shown in the library.
- Mocked Waydroid tests (parsing, error states, command construction).
- CI now attaches the built `.deb`, portable archive and `SHA256SUMS`
  to the GitHub release.

## [1.0.0] – 2026-12-02

### Added
- Initial public release of Universal App Runner.
- GTK3 interface with Home, Library, Install, Compatibility and Settings.
- Installer detection for `.exe`, `.msi`, `.apk`, `.xapk`, `.apks`, `.dmg`, `.pkg`.
- Wine backend with per-app prefixes and desktop integration.
- Waydroid backend with install / launch / uninstall support when available.
- Darling detection and clear limitation messaging.
- SQLite application library with search and launch history.
- Desktop entry generation following XDG.
- Distribution-aware dependency hints (APT, DNF, Pacman).
- Debian package and AppImage packaging scripts.
- Automated tests for detection, database, distro and desktop integration.
- User, troubleshooting and developer documentation.

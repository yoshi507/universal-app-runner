# Changelog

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

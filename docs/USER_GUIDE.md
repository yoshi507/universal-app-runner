# Universal App Runner – User Guide

## Installing applications

1. Open Universal App Runner.
2. Go to the **Install** tab (or drag a file onto the window / double-click a registered installer).
3. Select or drop your installer (`.exe`, `.msi`, `.apk`, …).
4. Review the detected format and backend.
5. Click **Install**.

If the needed backend is missing:

- **Windows (.exe / .msi)** — UAR offers to install Wine via your package manager (admin password required).
- **Android (.apk / …)** — UAR offers to install Waydroid, then points you at `waydroid init` / session start if needed.
- **macOS (.dmg / .pkg / .app)** — UAR warns that Darling is experimental and is usually not a simple package install; it shows upstream guidance instead of claiming success.

Windows installers then open under Wine. You complete the normal Windows installer UI. After that the app appears in **My Applications**.

Android APKs are installed into Waydroid when the container is available.

## Launching

- From **My Applications** inside UAR, or
- From your desktop application menu (entries start with the application name and are marked as installed via UAR).

## Uninstalling

Use the **Uninstall** button in the library. For Wine apps this removes the dedicated prefix. Confirm before proceeding – data inside the prefix may be deleted.

## Compatibility tab

Shows whether Wine, Waydroid and Darling are present, their versions, and known limitations. Use **Install …** buttons to install missing backends (when your distro packages them) without leaving the app.

## Themes

Settings → Theme: System / Light / Dark.

## File associations

The Debian package registers common installer MIME types. After installing the `.deb`, double-clicking an `.exe` or `.apk` should offer to open with Universal App Runner.

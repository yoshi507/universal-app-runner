# Universal App Runner – User Guide

## Installing applications

1. Open Universal App Runner.
2. Go to the **Install** tab (or drag a file onto the window).
3. Select or drop your installer (`.exe`, `.msi`, `.apk`, …).
4. Review the detected format and backend.
5. Click **Install**. UAR will create any required environment (e.g. Wine prefix) and record the application.

Windows installers open under Wine. You complete the normal Windows installer UI. After that the app appears in **My Applications**.

Android APKs are installed into Waydroid when the container is available.

## Launching

- From **My Applications** inside UAR, or
- From your desktop application menu (entries start with the application name and are marked as installed via UAR).

## Uninstalling

Use the **Uninstall** button in the library. For Wine apps this removes the dedicated prefix. Confirm before proceeding – data inside the prefix may be deleted.

## Compatibility tab

Shows whether Wine, Waydroid and Darling are present, their versions, and known limitations. Use this to diagnose missing backends.

## Themes

Settings → Theme: System / Light / Dark.

## File associations

The Debian package registers common installer MIME types. After installing the `.deb`, double-clicking an `.exe` or `.apk` should offer to open with Universal App Runner.

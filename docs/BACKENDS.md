# Backend Details

## Wine

- Primary backend for Windows `.exe` and `.msi`.
- One isolated prefix per application under `~/.local/share/universal-app-runner/wine-prefixes/`.
- Never overwrites existing user Wine prefixes outside UAR control.
- Proton detection is informational; selection is optional for advanced users.

## Waydroid

- Used for `.apk` files. Split `.xapk` / `.apks` packages cannot be
  installed by the Waydroid CLI, so UAR refuses them with an explanation
  instead of pretending (extract the base APK, or use an app store
  inside Waydroid).
- Install runs `waydroid app install <file.apk>`. UAR lists apps with
  `waydroid app list` before and after, so the record stores the real
  Android package name (e.g. `org.fdroid.fdroid`) — never the display
  name. Launch and uninstall use that package name
  (`waydroid app launch` / `waydroid app remove`); uninstall is verified
  against the app list.
- "Refresh Android apps" (library / Compatibility tab) imports apps
  already installed in Waydroid by package name and repairs older
  records that only knew a display name. "Open Android UI" runs
  `waydroid show-full-ui`, which is also the fallback when a package
  name is unknown or a direct launch fails — UAR says when it does this.
- Distinct states are reported honestly: Waydroid not installed;
  installed but not initialised (run `sudo waydroid init` once, then
  `waydroid session start` — UAR never runs init for you, it needs admin
  and downloads the Android images); session stopped (UAR tries
  `waydroid session start` once); and install/uninstall failures showing
  Waydroid's own error output.
- Requires a compatible kernel (binder) and a Wayland session. Apps
  needing Google Play Services or native ARM code may still fail.

## Darling

- Detected when present.
- Installation and launch of typical macOS software is **not** claimed to work.
- UAR surfaces limitations instead of silent failure or false success.

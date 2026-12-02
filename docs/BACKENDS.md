# Backend Details

## Wine

- Primary backend for Windows `.exe` and `.msi`.
- One isolated prefix per application under `~/.local/share/universal-app-runner/wine-prefixes/`.
- Never overwrites existing user Wine prefixes outside UAR control.
- Proton detection is informational; selection is optional for advanced users.

## Waydroid

- Used for `.apk` / `.xapk` / `.apks`.
- Requires a working Waydroid installation and running session.
- UAR will attempt to start the session when the user confirms an install.
- Split APKs are best-effort.

## Darling

- Detected when present.
- Installation and launch of typical macOS software is **not** claimed to work.
- UAR surfaces limitations instead of silent failure or false success.

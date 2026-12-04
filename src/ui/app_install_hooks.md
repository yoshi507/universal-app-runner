# Install hooks (apply to src/ui/app.py if your tree is older)

The full `src/ui/app.py` on the build machine already includes these behaviours.
Also requires `src/ui/backend_prompts.py` and updated `src/system/deps.py` (with `install_packages`).

## Behaviour

1. `.deb` Depends only: python3, python3-gi, gir1.2-gtk-3.0, libgtk-3-0 (Suggests wine/waydroid).
2. Opening `.exe` without Wine → dialog offers to install Wine packages via pkexec.
3. Opening `.apk` without Waydroid → dialog offers Waydroid + setup notes (`waydroid init` / session start).
4. Opening `.dmg` without Darling → experimental warning + upstream install guidance; no false success.

Compatibility tab also has **Install …** buttons for missing backends.

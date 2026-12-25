#!/bin/bash
# Build a simple but valid .deb for Universal App Runner
set -euo pipefail

VERSION="${1:-1.1.1}"
VERSION="${VERSION#v}"
# Pure Python/GTK — no compiled code, so the deb is architecture-
# independent and installs on amd64 and arm64 (Raspberry Pi) alike.
ARCH="all"
PKG_NAME="universal-app-runner"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/packaging/deb-build"
OUT="$ROOT/dist"

rm -rf "$BUILD"
mkdir -p "$BUILD/DEBIAN" \
         "$BUILD/usr/bin" \
         "$BUILD/usr/share/$PKG_NAME" \
         "$BUILD/usr/share/applications" \
         "$BUILD/usr/share/icons/hicolor/scalable/apps" \
         "$BUILD/usr/share/doc/$PKG_NAME" \
         "$OUT"

# Copy application
cp -r "$ROOT/src" "$BUILD/usr/share/$PKG_NAME/"
find "$BUILD/usr/share/$PKG_NAME/src" -name __pycache__ -type d -prune -exec rm -rf {} +
cp "$ROOT/pyproject.toml" "$BUILD/usr/share/$PKG_NAME/" 2>/dev/null || true
cp "$ROOT/README.md" "$BUILD/usr/share/doc/$PKG_NAME/"
cp "$ROOT/LICENSE" "$BUILD/usr/share/doc/$PKG_NAME/" 2>/dev/null || true

# Launcher script
cat > "$BUILD/usr/bin/universal-app-runner" << 'LAUNCH'
#!/bin/bash
export PYTHONPATH="/usr/share/universal-app-runner${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m src.main "$@"
LAUNCH
chmod 755 "$BUILD/usr/bin/universal-app-runner"

# Desktop entry
cat > "$BUILD/usr/share/applications/universal-app-runner.desktop" << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=Universal App Runner
Comment=Install and launch Windows, Android and macOS applications on Linux
Exec=universal-app-runner %F
Icon=universal-app-runner
Terminal=false
Categories=Utility;System;
MimeType=application/x-ms-dos-executable;application/x-msi;application/vnd.android.package-archive;
StartupNotify=true
DESK

# Simple SVG icon placeholder
cat > "$BUILD/usr/share/icons/hicolor/scalable/apps/universal-app-runner.svg" << 'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="12" fill="#1a1a2e"/>
  <text x="32" y="40" text-anchor="middle" font-size="22" fill="#4fc3f7" font-family="sans-serif" font-weight="bold">UAR</text>
</svg>
SVG

# Control file — only real UAR runtime deps; backends are optional (Suggests)
INSTALLED_SIZE=$(du -sk "$BUILD" | cut -f1)
cat > "$BUILD/DEBIAN/control" << CTRL
Package: $PKG_NAME
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, libgtk-3-0
Suggests: wine, winetricks, waydroid
Maintainer: Universal App Runner contributors <noreply@example.com>
Description: Universal App Runner - compatibility application manager
 Unified platform for installing and launching Windows (Wine),
 Android (Waydroid) and limited macOS (Darling) applications on Linux.
 .
 Wine, Waydroid and Darling are NOT hard dependencies. UAR installs
 only its own runtime packages; it offers to install compatibility
 backends when you open a matching installer (.exe, .apk, .dmg, etc.).
Installed-Size: $INSTALLED_SIZE
CTRL

# postinst
cat > "$BUILD/DEBIAN/postinst" << 'POST'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null; then
  update-desktop-database -q /usr/share/applications || true
fi
if command -v gtk-update-icon-cache >/dev/null; then
  gtk-update-icon-cache -q /usr/share/icons/hicolor 2>/dev/null || true
fi
POST
chmod 755 "$BUILD/DEBIAN/postinst"

find "$BUILD" -type d -exec chmod 755 {} +
chmod 755 "$BUILD/usr/bin/universal-app-runner" "$BUILD/DEBIAN/postinst"
dpkg-deb --build "$BUILD" "$OUT/${PKG_NAME}_${VERSION}_${ARCH}.deb"
echo "Built: $OUT/${PKG_NAME}_${VERSION}_${ARCH}.deb"

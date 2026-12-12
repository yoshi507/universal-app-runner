#!/bin/bash
# Best-effort AppImage build script.
# Requires appimagetool on PATH for a real AppImage.
# Falls back to a portable directory structure if tools are missing.
set -euo pipefail

VERSION="${1:-1.1.0}"
VERSION="${VERSION#v}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/dist"
APPDIR="$ROOT/packaging/AppDir"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/universal-app-runner" \
         "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/scalable/apps" \
         "$OUT"

cp -r "$ROOT/src" "$APPDIR/usr/share/universal-app-runner/"
find "$APPDIR/usr/share/universal-app-runner/src" -name __pycache__ -type d -prune -exec rm -rf {} +
cp "$ROOT/README.md" "$APPDIR/" 2>/dev/null || true

cat > "$APPDIR/AppRun" << 'RUN'
#!/bin/bash
HERE="$(dirname "$(readlink -f "$0")")"
export PYTHONPATH="$HERE/usr/share/universal-app-runner${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m src.main "$@"
RUN
chmod 755 "$APPDIR/AppRun"

cat > "$APPDIR/usr/bin/universal-app-runner" << 'BIN'
#!/bin/bash
HERE="$(dirname "$(readlink -f "$0")")/../.."
export PYTHONPATH="$HERE/usr/share/universal-app-runner${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m src.main "$@"
BIN
chmod 755 "$APPDIR/usr/bin/universal-app-runner"

cat > "$APPDIR/universal-app-runner.desktop" << 'DESK'
[Desktop Entry]
Name=Universal App Runner
Exec=universal-app-runner
Icon=universal-app-runner
Type=Application
Categories=Utility;
DESK
cp "$APPDIR/universal-app-runner.desktop" "$APPDIR/usr/share/applications/"

cat > "$APPDIR/usr/share/icons/hicolor/scalable/apps/universal-app-runner.svg" << 'SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="12" fill="#1a1a2e"/>
  <text x="32" y="40" text-anchor="middle" font-size="22" fill="#4fc3f7" font-family="sans-serif" font-weight="bold">UAR</text>
</svg>
SVG
cp "$APPDIR/usr/share/icons/hicolor/scalable/apps/universal-app-runner.svg" "$APPDIR/universal-app-runner.svg"

if command -v appimagetool >/dev/null 2>&1; then
  ARCH=x86_64 appimagetool "$APPDIR" "$OUT/Universal-App-Runner-x86_64.AppImage"
  chmod +x "$OUT/Universal-App-Runner-x86_64.AppImage"
  echo "AppImage built: $OUT/Universal-App-Runner-x86_64.AppImage"
else
  echo "appimagetool not found – creating portable tarball instead"
  tar -C "$ROOT/packaging" -czf "$OUT/Universal-App-Runner-${VERSION}-portable.tar.gz" AppDir
  echo "Portable archive: $OUT/Universal-App-Runner-${VERSION}-portable.tar.gz"
  echo "To produce a real AppImage, install appimagetool and re-run this script."
fi

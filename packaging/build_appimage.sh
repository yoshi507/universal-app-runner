#!/bin/bash
# Best-effort AppImage build script.
# Requires appimagetool on PATH for a real AppImage.
# Falls back to a portable directory structure if tools are missing.
set -euo pipefail

VERSION="${1:-1.1.1}"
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

# Native architecture of this build host (x86_64 or aarch64/ARM64).
APPIMAGE_ARCH="$(uname -m)"
case "$APPIMAGE_ARCH" in
  x86_64|aarch64) ;;
  *) echo "unsupported architecture: $APPIMAGE_ARCH (need x86_64 or aarch64)" >&2; exit 1 ;;
esac
APPIMAGETOOL="$(command -v appimagetool || true)"
if [ -z "$APPIMAGETOOL" ]; then
  echo "appimagetool not found; downloading the $APPIMAGE_ARCH build..."
  if curl -fsSL -o /tmp/appimagetool \
      "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${APPIMAGE_ARCH}.AppImage"; then
    chmod +x /tmp/appimagetool
    APPIMAGETOOL="/tmp/appimagetool --appimage-extract-and-run"
  fi
fi
if [ -n "$APPIMAGETOOL" ]; then
  ARCH="$APPIMAGE_ARCH" $APPIMAGETOOL "$APPDIR" "$OUT/Universal-App-Runner-${VERSION}-${APPIMAGE_ARCH}.AppImage"
  chmod +x "$OUT/Universal-App-Runner-${VERSION}-${APPIMAGE_ARCH}.AppImage"
  echo "AppImage built: $OUT/Universal-App-Runner-${VERSION}-${APPIMAGE_ARCH}.AppImage"
else
  echo "appimagetool unavailable – creating portable tarball instead"
  tar -C "$ROOT/packaging" -czf "$OUT/Universal-App-Runner-${VERSION}-${APPIMAGE_ARCH}-portable.tar.gz" AppDir
  echo "Portable archive: $OUT/Universal-App-Runner-${VERSION}-${APPIMAGE_ARCH}-portable.tar.gz"
fi

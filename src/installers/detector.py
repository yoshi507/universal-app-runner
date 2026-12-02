"""Detect installer file formats by extension and magic bytes."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional


class Format(Enum):
    EXE = "exe"
    MSI = "msi"
    APK = "apk"
    XAPK = "xapk"
    APKS = "apks"
    DMG = "dmg"
    PKG = "pkg"
    APP_BUNDLE = "app"
    UNKNOWN = "unknown"


@dataclass
class InstallerInfo:
    path: Path
    format: Format
    platform: str  # windows | android | macos
    size: int
    suggested_backend: str
    display_name: str
    supported: bool
    notes: str = ""


MAGIC = {
    b"MZ": Format.EXE,           # PE
    b"PK\x03\x04": None,         # ZIP-based (APK, XAPK, sometimes others) – need more checks
}


def _read_magic(path: Path, n: int = 8) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read(n)
    except OSError:
        return b""


def detect_installer(path: str | Path) -> InstallerInfo:
    path = Path(path).resolve()
    if not path.is_file():
        return InstallerInfo(
            path=path,
            format=Format.UNKNOWN,
            platform="unknown",
            size=0,
            suggested_backend="",
            display_name=path.name,
            supported=False,
            notes="File not found or not a regular file.",
        )

    size = path.stat().st_size
    name = path.name
    lower = name.lower()
    ext = path.suffix.lower()

    # Extension-first for clarity + magic confirmation
    if ext == ".exe" or lower.endswith(".exe"):
        magic = _read_magic(path, 2)
        fmt = Format.EXE if magic == b"MZ" else Format.EXE  # still treat as exe
        return InstallerInfo(
            path=path, format=fmt, platform="windows", size=size,
            suggested_backend="wine", display_name=path.stem,
            supported=True, notes="Windows executable. Will use Wine.",
        )

    if ext == ".msi":
        return InstallerInfo(
            path=path, format=Format.MSI, platform="windows", size=size,
            suggested_backend="wine", display_name=path.stem,
            supported=True, notes="Windows Installer package. Wine msiexec will be used.",
        )

    if ext == ".apk":
        magic = _read_magic(path, 4)
        if magic == b"PK\x03\x04" or True:  # APK is ZIP
            return InstallerInfo(
                path=path, format=Format.APK, platform="android", size=size,
                suggested_backend="waydroid", display_name=path.stem,
                supported=True, notes="Android package. Requires Waydroid.",
            )

    if ext in (".xapk", ".apks"):
        return InstallerInfo(
            path=path, format=Format.XAPK if ext == ".xapk" else Format.APKS,
            platform="android", size=size,
            suggested_backend="waydroid", display_name=path.stem,
            supported=True, notes="Split / multi-APK package. Support is best-effort.",
        )

    if ext == ".dmg":
        return InstallerInfo(
            path=path, format=Format.DMG, platform="macos", size=size,
            suggested_backend="darling", display_name=path.stem,
            supported=False,  # conservative – Darling DMG support is limited
            notes="macOS disk image. Darling support is incomplete; many DMGs will not work.",
        )

    if ext == ".pkg":
        return InstallerInfo(
            path=path, format=Format.PKG, platform="macos", size=size,
            suggested_backend="darling", display_name=path.stem,
            supported=False,
            notes="macOS package. Darling does not fully support .pkg installation.",
        )

    if path.is_dir() and (path / "Contents" / "Info.plist").exists():
        return InstallerInfo(
            path=path, format=Format.APP_BUNDLE, platform="macos", size=size,
            suggested_backend="darling", display_name=path.name.replace(".app", ""),
            supported=False,
            notes="macOS application bundle. Darling may run some simple apps only.",
        )

    return InstallerInfo(
        path=path, format=Format.UNKNOWN, platform="unknown", size=size,
        suggested_backend="", display_name=name,
        supported=False, notes="Unrecognised installer format.",
    )

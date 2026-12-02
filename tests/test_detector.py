"""Tests for installer detection."""

import tempfile
from pathlib import Path

import pytest

from src.installers.detector import detect_installer, Format


def test_exe_detection(tmp_path):
    p = tmp_path / "setup.exe"
    p.write_bytes(b"MZ" + b"\x00" * 100)
    info = detect_installer(p)
    assert info.format == Format.EXE
    assert info.platform == "windows"
    assert info.suggested_backend == "wine"
    assert info.supported is True


def test_msi_detection(tmp_path):
    p = tmp_path / "app.msi"
    p.write_bytes(b"\xd0\xcf\x11\xe0" + b"\x00" * 50)  # OLE magic-ish
    info = detect_installer(p)
    assert info.format == Format.MSI
    assert info.platform == "windows"


def test_apk_detection(tmp_path):
    p = tmp_path / "app.apk"
    p.write_bytes(b"PK\x03\x04" + b"\x00" * 50)
    info = detect_installer(p)
    assert info.format == Format.APK
    assert info.platform == "android"
    assert info.suggested_backend == "waydroid"


def test_unknown(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("hello")
    info = detect_installer(p)
    assert info.format == Format.UNKNOWN
    assert info.supported is False


def test_missing_file():
    info = detect_installer("/nonexistent/path/foo.exe")
    assert info.supported is False

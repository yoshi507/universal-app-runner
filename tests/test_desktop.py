"""Tests for desktop integration."""

from pathlib import Path

from src.database.db import ApplicationRecord
from src.integration.desktop import DesktopIntegrator


def test_create_and_remove_launcher(tmp_path, monkeypatch):
    integ = DesktopIntegrator()
    monkeypatch.setattr(integ, "user_apps", tmp_path)
    rec = ApplicationRecord(
        id="abc12345-6789",
        name="Demo App",
        platform="windows",
        backend="wine",
        install_path="/tmp",
        launch_command="/tmp/demo.exe",
        wine_prefix="/tmp/prefix",
    )
    path = integ.create_launcher(rec)
    assert path.exists()
    text = path.read_text()
    assert "Demo App" in text
    assert "X-UAR-ID=abc12345-6789" in text
    assert integ.remove_launcher(rec) is True

"""Tests for application database."""

import tempfile
from pathlib import Path

import pytest

from src.database.db import ApplicationDatabase, ApplicationRecord


@pytest.fixture
def db(tmp_path):
    return ApplicationDatabase(db_path=tmp_path / "test.db")


def test_add_and_get(db):
    rec = ApplicationRecord(
        id="test-1",
        name="Test App",
        platform="windows",
        backend="wine",
        install_path="/tmp/prefix",
        launch_command="/tmp/app.exe",
    )
    db.add(rec)
    got = db.get("test-1")
    assert got is not None
    assert got.name == "Test App"
    assert got.platform == "windows"


def test_list_and_search(db):
    db.add(ApplicationRecord(id="1", name="Alpha", platform="windows", backend="wine",
                             install_path="/a", launch_command="a"))
    db.add(ApplicationRecord(id="2", name="Beta", platform="android", backend="waydroid",
                             install_path="/b", launch_command="b"))
    assert len(db.list_all()) == 2
    assert len(db.list_all(platform="windows")) == 1
    assert len(db.search("alp")) == 1


def test_remove(db):
    db.add(ApplicationRecord(id="x", name="X", platform="windows", backend="wine",
                             install_path="/x", launch_command="x"))
    assert db.remove("x") is True
    assert db.get("x") is None


def test_launch_history(db):
    db.add(ApplicationRecord(id="y", name="Y", platform="windows", backend="wine",
                             install_path="/y", launch_command="y"))
    db.record_launch("y")
    got = db.get("y")
    assert got.launch_count == 1
    assert got.last_launched is not None

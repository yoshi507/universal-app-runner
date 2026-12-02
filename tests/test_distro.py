"""Tests for distribution detection."""

from src.system.distro import detect_distribution, DistroFamily, get_package_manager


def test_detect_runs():
    d = detect_distribution()
    assert d.name
    assert isinstance(d.family, DistroFamily)


def test_package_manager():
    pm = get_package_manager()
    # Should not raise
    assert pm.family is not None

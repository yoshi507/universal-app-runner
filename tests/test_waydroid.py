"""Mocked Waydroid tests: parsing, distinct error states, command construction.

No real Waydroid is needed: ``shutil.which``/``subprocess.run``/``Popen``
in the backend module are replaced with a small stateful fake CLI.
"""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from src.backends.waydroid import WaydroidBackend
from src.database.db import ApplicationRecord
from src.installers.detector import Format, InstallerInfo
from src.system.waydroid_probe import (
    WaydroidState,
    is_package_name,
    parse_app_list,
    parse_status_output,
)

RUNNING = "Session:\tRUNNING\nContainer:\tRUNNING\nVendor type:\tMAINLINE\n"
STOPPED = "Session:\tSTOPPED\nContainer:\tSTOPPED\nVendor type:\tMAINLINE\n"

APP_LIST = """Name: F-Droid
packageName: org.fdroid.fdroid
categories:
    android.intent.category.LAUNCHER

Name: Settings
packageName: com.android.settings
categories:
    android.intent.category.LAUNCHER
"""


# -- pure parsing -----------------------------------------------------------


def test_parse_app_list_real_format():
    apps = parse_app_list(APP_LIST)
    assert [(a.name, a.package_name) for a in apps] == [
        ("F-Droid", "org.fdroid.fdroid"),
        ("Settings", "com.android.settings"),
    ]
    assert apps[0].categories == ["android.intent.category.LAUNCHER"]


def test_parse_app_list_tolerates_variants_and_skips_packageless():
    text = (
        "Name: No Package Here\n"
        "categories:\n    android.intent.category.LAUNCHER\n\n"
        "packageName: com.example.solo\n\n"
        "Name: Inline Cats\n"
        "Package: com.example.inline\n"
        "categories: android.intent.category.LAUNCHER, android.intent.category.DEFAULT\n\n"
        "Name: Duplicate\n"
        "packageName: com.example.inline\n"
    )
    apps = parse_app_list(text)
    assert [a.package_name for a in apps] == ["com.example.solo", "com.example.inline"]
    assert apps[0].name == "com.example.solo"  # name falls back to package
    assert apps[1].categories == [
        "android.intent.category.LAUNCHER",
        "android.intent.category.DEFAULT",
    ]
    assert parse_app_list("") == []
    assert parse_app_list("garbage\nmore garbage") == []


def test_parse_status_output_states():
    assert parse_status_output(RUNNING) is WaydroidState.RUNNING
    assert parse_status_output(STOPPED) is WaydroidState.STOPPED
    assert parse_status_output("Session:\tRUNNING\nContainer:\tSTOPPED\n") is WaydroidState.STOPPED
    assert parse_status_output("Waydroid is not initialized, run waydroid init") is WaydroidState.NOT_INITIALISED
    assert parse_status_output("") is WaydroidState.UNKNOWN
    assert parse_status_output("something else entirely") is WaydroidState.UNKNOWN


def test_is_package_name_rejects_display_names():
    assert is_package_name("org.fdroid.fdroid")
    assert is_package_name("com.example.my_app2")
    assert not is_package_name("F-Droid")
    assert not is_package_name("My App")
    assert not is_package_name("")
    assert not is_package_name(None)
    assert not is_package_name("nodots")


# -- fake CLI -----------------------------------------------------------------


class FakeWaydroid:
    """Stateful stand-in for the waydroid CLI."""

    def __init__(self, *, present=True, initialised=True, running=True):
        self.present = present
        self.initialised = initialised
        self.running = running
        self.apps = [("Settings", "com.android.settings")]
        self.calls = []       # subprocess.run argument lists
        self.popen_calls = []
        self.install_rc = 0
        self.install_out = ""
        self.install_err = ""
        self.install_adds = ("F-Droid", "org.fdroid.fdroid")  # or None
        self.launch_rc = 0
        self.launch_err = ""
        self.remove_rc = 0
        self.remove_err = ""
        self.remove_works = True
        self.session_start_rc = 0
        self.session_start_err = ""
        self.session_start_works = True
        self.list_rc = 0
        self.list_err = ""

    def which(self, name):
        return "/usr/bin/waydroid" if (self.present and name == "waydroid") else None

    def run(self, cmd, capture_output=True, text=True, timeout=None):
        self.calls.append(list(cmd))
        args = cmd[1:]
        if args == ["status"]:
            out = RUNNING if self.running else STOPPED
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        if args == ["session", "start"]:
            if self.session_start_rc == 0 and self.session_start_works:
                self.running = True
            return subprocess.CompletedProcess(
                cmd, self.session_start_rc, stdout="", stderr=self.session_start_err
            )
        if args == ["app", "list"]:
            if self.list_rc != 0:
                return subprocess.CompletedProcess(cmd, self.list_rc, stdout="", stderr=self.list_err)
            out = "".join(
                f"Name: {name}\npackageName: {pkg}\ncategories:\n"
                "    android.intent.category.LAUNCHER\n\n"
                for name, pkg in self.apps
            )
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        if args[:2] == ["app", "install"]:
            if self.install_rc == 0 and self.install_adds:
                if self.install_adds not in self.apps:
                    self.apps.append(self.install_adds)
            return subprocess.CompletedProcess(
                cmd, self.install_rc, stdout=self.install_out, stderr=self.install_err
            )
        if args[:2] == ["app", "launch"]:
            return subprocess.CompletedProcess(
                cmd, self.launch_rc, stdout="", stderr=self.launch_err
            )
        if args[:2] == ["app", "remove"]:
            if self.remove_rc == 0 and self.remove_works:
                self.apps = [(n, p) for n, p in self.apps if p != args[2]]
            return subprocess.CompletedProcess(
                cmd, self.remove_rc, stdout="", stderr=self.remove_err
            )
        raise AssertionError(f"unexpected command: {cmd}")

    def popen(self, cmd, **kwargs):
        self.popen_calls.append(list(cmd))
        return object()


@pytest.fixture
def make_backend(tmp_path):
    def _make(fake):
        data_dir = tmp_path / "waydroid-data"
        if fake.initialised:
            (data_dir / "images").mkdir(parents=True)
            (data_dir / "images" / "system.img").write_bytes(b"img")
        return WaydroidBackend(data_dir=data_dir)

    return _make


def patched(fake):
    return (
        patch("src.backends.waydroid.shutil.which", side_effect=fake.which),
        patch("src.backends.waydroid.subprocess.run", side_effect=fake.run),
        patch("src.backends.waydroid.subprocess.Popen", side_effect=fake.popen),
    )


def run_with(fake, fn):
    p1, p2, p3 = patched(fake)
    with p1, p2, p3:
        return fn()


def apk_info(tmp_path, name="F-Droid.apk", fmt=Format.APK):
    path = tmp_path / name
    path.write_bytes(b"PK\x03\x04" + b"\x00" * 32)
    return InstallerInfo(
        path=path, format=fmt, platform="android", size=path.stat().st_size,
        suggested_backend="waydroid", display_name=path.stem, supported=True,
    )


def android_record(**overrides):
    base = dict(
        id="rec-1", name="F-Droid", platform="android", backend="waydroid",
        install_path="", launch_command="org.fdroid.fdroid",
        settings={"package_name": "org.fdroid.fdroid"},
    )
    base.update(overrides)
    return ApplicationRecord(**base)


# -- distinct error states ------------------------------------------------------


def test_absent_is_distinct(make_backend, tmp_path):
    fake = FakeWaydroid(present=False)
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert not result.success
    assert result.error_code == "waydroid_absent"
    assert "not installed" in result.message
    assert fake.calls == []  # never invoked a missing binary


def test_not_initialised_is_distinct_and_never_auto_inits(make_backend, tmp_path):
    fake = FakeWaydroid(initialised=False, running=False)
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert not result.success
    assert result.error_code == "waydroid_not_initialised"
    assert "sudo waydroid init" in result.error
    assert not any("init" in c for c in fake.calls)


def test_stopped_session_is_started_then_install_proceeds(make_backend, tmp_path):
    fake = FakeWaydroid(running=False)
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert result.success, result
    assert ["/usr/bin/waydroid", "session", "start"] in fake.calls


def test_stopped_session_that_will_not_start_is_distinct(make_backend, tmp_path):
    fake = FakeWaydroid(running=False)
    fake.session_start_rc = 1
    fake.session_start_err = "binder device missing"
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert not result.success
    assert result.error_code == "waydroid_session_stopped"
    assert "binder device missing" in result.error


# -- install ---------------------------------------------------------------------


def test_install_stores_package_name_not_display_name(make_backend, tmp_path):
    fake = FakeWaydroid()
    backend = make_backend(fake)
    info = apk_info(tmp_path)
    result = run_with(fake, lambda: backend.install(info))
    assert result.success, result
    assert result.record.launch_command == "org.fdroid.fdroid"
    assert result.record.settings["package_name"] == "org.fdroid.fdroid"
    assert result.record.name == "F-Droid"
    install_calls = [c for c in fake.calls if c[1:3] == ["app", "install"]]
    assert install_calls == [["/usr/bin/waydroid", "app", "install", str(info.path)]]


def test_install_failure_reports_stderr(make_backend, tmp_path):
    fake = FakeWaydroid()
    fake.install_rc = 1
    fake.install_err = "Failed to install APK: INSTALL_FAILED_VERSION_DOWNGRADE"
    fake.install_adds = None
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert not result.success
    assert result.error_code == "install_failed"
    assert "INSTALL_FAILED_VERSION_DOWNGRADE" in result.error
    assert result.record is None


def test_install_stdout_failure_despite_zero_exit(make_backend, tmp_path):
    fake = FakeWaydroid()
    fake.install_out = "Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]"
    fake.install_adds = None
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert not result.success
    assert result.error_code == "install_failed"
    assert "INSUFFICIENT_STORAGE" in result.error


def test_install_reinstall_matches_existing_package_by_name(make_backend, tmp_path):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))  # already installed
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path)))
    assert result.success
    assert result.record.launch_command == "org.fdroid.fdroid"


def test_install_unidentifiable_package_is_honest(make_backend, tmp_path):
    fake = FakeWaydroid()
    fake.install_adds = None  # install claims success, nothing new appears
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.install(apk_info(tmp_path, name="Mystery.apk")))
    assert result.success
    assert result.error_code == "package_unknown"
    assert result.record.launch_command == ""  # never the display name
    assert result.record.settings["package_name"] is None


def test_split_package_refused_honestly(make_backend, tmp_path):
    fake = FakeWaydroid()
    backend = make_backend(fake)
    result = run_with(
        fake, lambda: backend.install(apk_info(tmp_path, name="app.xapk", fmt=Format.XAPK))
    )
    assert not result.success
    assert result.error_code == "unsupported_split_package"
    assert fake.calls == []


# -- list / discover ---------------------------------------------------------------


def test_list_apps_and_discover(make_backend):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))
    backend = make_backend(fake)
    apps, err = run_with(fake, backend.list_apps)
    assert err is None
    assert [a.package_name for a in apps] == ["com.android.settings", "org.fdroid.fdroid"]
    records = run_with(fake, backend.discover)
    assert {r.launch_command for r in records} == {
        "com.android.settings", "org.fdroid.fdroid"
    }
    # Stable ids: discovering twice gives the same record ids.
    assert [r.id for r in records] == [r.id for r in run_with(fake, backend.discover)]


def test_list_failure_is_distinct(make_backend):
    fake = FakeWaydroid()
    fake.list_rc = 1
    fake.list_err = "session not ready"
    backend = make_backend(fake)
    apps, err = run_with(fake, backend.list_apps)
    assert apps == []
    assert err.error_code == "list_failed"
    assert "session not ready" in err.error


# -- launch -------------------------------------------------------------------------


def test_launch_uses_package_name(make_backend):
    fake = FakeWaydroid()
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.launch(android_record()))
    assert result.success
    assert ["/usr/bin/waydroid", "app", "launch", "org.fdroid.fdroid"] in fake.calls
    assert fake.popen_calls == []


def test_launch_failure_falls_back_to_full_ui(make_backend):
    fake = FakeWaydroid()
    fake.launch_rc = 1
    fake.launch_err = "no such package"
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.launch(android_record()))
    assert result.success
    assert result.error_code == "launch_failed_fallback_full_ui"
    assert "no such package" in result.error
    assert fake.popen_calls == [["/usr/bin/waydroid", "show-full-ui"]]


def test_launch_legacy_display_name_record_resolves_package(make_backend):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))
    backend = make_backend(fake)
    legacy = android_record(launch_command="F-Droid", settings={})
    result = run_with(fake, lambda: backend.launch(legacy))
    assert result.success
    assert ["/usr/bin/waydroid", "app", "launch", "org.fdroid.fdroid"] in fake.calls


def test_launch_unknown_package_opens_full_ui(make_backend):
    fake = FakeWaydroid()
    backend = make_backend(fake)
    unknown = android_record(name="Mystery", launch_command="", settings={"package_name": None})
    result = run_with(fake, lambda: backend.launch(unknown))
    assert result.success
    assert result.error_code == "launch_fallback_full_ui"
    assert fake.popen_calls == [["/usr/bin/waydroid", "show-full-ui"]]
    assert not any(c[1:3] == ["app", "launch"] for c in fake.calls)


def test_show_full_ui_absent_is_distinct(make_backend):
    fake = FakeWaydroid(present=False)
    backend = make_backend(fake)
    result = run_with(fake, backend.show_full_ui)
    assert not result.success
    assert result.error_code == "waydroid_absent"


# -- uninstall ------------------------------------------------------------------------


def test_uninstall_removes_by_package_and_verifies(make_backend):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.uninstall(android_record()))
    assert result.success, result
    assert ["/usr/bin/waydroid", "app", "remove", "org.fdroid.fdroid"] in fake.calls
    assert ("F-Droid", "org.fdroid.fdroid") not in fake.apps


def test_uninstall_failure_reports_stderr(make_backend):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))
    fake.remove_rc = 1
    fake.remove_err = "DELETE_FAILED_INTERNAL_ERROR"
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.uninstall(android_record()))
    assert not result.success
    assert result.error_code == "uninstall_failed"
    assert "DELETE_FAILED_INTERNAL_ERROR" in result.error


def test_uninstall_still_listed_is_failure(make_backend):
    fake = FakeWaydroid()
    fake.apps.append(("F-Droid", "org.fdroid.fdroid"))
    fake.remove_works = False  # rc=0 but package remains
    backend = make_backend(fake)
    result = run_with(fake, lambda: backend.uninstall(android_record()))
    assert not result.success
    assert result.error_code == "uninstall_failed"


def test_uninstall_unknown_package_never_guesses(make_backend):
    fake = FakeWaydroid()
    backend = make_backend(fake)
    unknown = android_record(name="Mystery", launch_command="Mystery", settings={})
    result = run_with(fake, lambda: backend.uninstall(unknown))
    assert not result.success
    assert result.error_code == "package_unknown"
    assert not any(c[1:3] == ["app", "remove"] for c in fake.calls)

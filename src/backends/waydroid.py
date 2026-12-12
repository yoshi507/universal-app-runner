"""Waydroid backend for Android applications.

Real operations, all through the ``waydroid`` CLI:

- install:   ``waydroid app install <file.apk>``
- list:      ``waydroid app list`` (parsed into name + packageName)
- launch:    ``waydroid app launch <package.name>``
- uninstall: ``waydroid app remove <package.name>``
- fallback:  ``waydroid show-full-ui`` (full Android UI)

The package name — never the display name — is stored as the record's
``launch_command`` (and in ``settings["package_name"]``).  It is identified
by diffing ``waydroid app list`` before/after install, falling back to a
unique display-name match for reinstalls/updates.

Distinct, honest errors are returned via ``BackendResult.error_code``:
``waydroid_absent``, ``waydroid_not_initialised``,
``waydroid_session_stopped``, ``waydroid_status_unknown``,
``unsupported_split_package``, ``install_failed`` (with Waydroid's stderr),
``package_unknown``, ``uninstall_failed`` and
``launch_failed_fallback_full_ui``.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from src.backends.base import Backend, BackendResult
from src.database.db import ApplicationRecord
from src.installers.detector import Format, InstallerInfo
from src.system.deps import BackendStatus, DependencyChecker
from src.system.waydroid_probe import (
    DEFAULT_DATA_DIR,
    WaydroidApp,
    WaydroidState,
    find_app,
    is_initialised,
    is_package_name,
    parse_app_list,
    parse_status_output,
)

__all__ = ["WaydroidBackend", "WaydroidApp", "WaydroidState", "parse_app_list"]

_INSTALL_FAILURE_RE = re.compile(r"(INSTALL_FAILED|Failure\s*\[)", re.IGNORECASE)


class WaydroidBackend(Backend):
    name = "waydroid"

    def __init__(self, data_dir: Path = DEFAULT_DATA_DIR) -> None:
        self.checker = DependencyChecker()
        self.data_dir = Path(data_dir)

    def status(self) -> BackendStatus:
        return self.checker.check_waydroid()

    def can_handle(self, info: InstallerInfo) -> bool:
        return info.platform == "android" and info.format in (
            Format.APK,
            Format.XAPK,
            Format.APKS,
        )

    def _binary(self) -> Optional[str]:
        return shutil.which("waydroid")

    def probe_state(self) -> Tuple[WaydroidState, str, List[str]]:
        """Return (state, human detail, log lines) without changing anything."""
        waydroid = self._binary()
        if not waydroid:
            return (
                WaydroidState.ABSENT,
                "Waydroid is not installed (no 'waydroid' binary on PATH).",
                ["waydroid binary not found on PATH"],
            )
        try:
            r = subprocess.run(
                [waydroid, "status"], capture_output=True, text=True, timeout=15
            )
            out = "\n".join(p for p in (r.stdout, r.stderr) if p).strip()
        except subprocess.TimeoutExpired:
            return (
                WaydroidState.UNKNOWN,
                "Waydroid is installed but 'waydroid status' timed out.",
                ["waydroid status timed out after 15s"],
            )
        except OSError as e:
            return (
                WaydroidState.UNKNOWN,
                f"Waydroid is installed but could not be run: {e}",
                [f"waydroid status failed to start: {e}"],
            )

        state = parse_status_output(out)
        log = [f"waydroid status: {out.splitlines()[0] if out else '(no output)'}"]
        if state is WaydroidState.RUNNING:
            return state, "Waydroid session is running.", log
        if state in (WaydroidState.STOPPED, WaydroidState.UNKNOWN):
            if not is_initialised(self.data_dir):
                return (
                    WaydroidState.NOT_INITIALISED,
                    "Waydroid is installed but has not been initialised yet. "
                    "Run 'sudo waydroid init' once (downloads the Android "
                    "images), then 'waydroid session start'.",
                    log + [f"No Waydroid init markers under {self.data_dir}"],
                )
            if state is WaydroidState.STOPPED:
                return state, "Waydroid is initialised but its session is stopped.", log
            return (
                WaydroidState.UNKNOWN,
                "Waydroid is installed but its status could not be "
                f"understood. Output was: {out[:300] or '(empty)'}",
                log,
            )
        return (
            state,
            "Waydroid is installed but has not been initialised yet. "
            "Run 'sudo waydroid init' once, then 'waydroid session start'.",
            log,
        )

    def _state_error(self, state: WaydroidState, detail: str, log: List[str]) -> BackendResult:
        messages = {
            WaydroidState.ABSENT: (
                "Waydroid is not installed.",
                "waydroid_absent",
                [
                    "Install Waydroid with your package manager, then run:",
                    "  sudo waydroid init",
                    "  waydroid session start",
                ],
            ),
            WaydroidState.NOT_INITIALISED: (
                "Waydroid is installed but not initialised yet.",
                "waydroid_not_initialised",
                [
                    "Run the one-time setup (needs admin, downloads Android images):",
                    "  sudo waydroid init",
                    "Then start the session:",
                    "  waydroid session start",
                    "Waydroid needs a Wayland session and a compatible kernel (binder).",
                ],
            ),
            WaydroidState.STOPPED: (
                "Waydroid session is stopped and could not be started.",
                "waydroid_session_stopped",
                ["Try manually: waydroid session start", "Then check: waydroid status"],
            ),
            WaydroidState.UNKNOWN: (
                "Waydroid status could not be determined.",
                "waydroid_status_unknown",
                ["Check manually: waydroid status"],
            ),
        }
        message, code, hints = messages.get(
            state, ("Waydroid is not ready.", "waydroid_status_unknown", [])
        )
        return BackendResult(
            success=False, message=message, error=detail, error_code=code, log=log + hints
        )

    def _ensure_running(self) -> Tuple[bool, Optional[BackendResult], List[str]]:
        """Make sure the session is running, starting it once if stopped.

        Never runs ``waydroid init`` automatically: that needs root and
        downloads gigabytes of Android images, so it stays an explicit
        user step.
        """
        state, detail, log = self.probe_state()
        if state is WaydroidState.RUNNING:
            return True, None, log
        if state is not WaydroidState.STOPPED:
            return False, self._state_error(state, detail, log), log

        waydroid = self._binary()
        log.append("Waydroid session stopped; trying: waydroid session start")
        try:
            start = subprocess.run(
                [waydroid, "session", "start"],
                capture_output=True, text=True, timeout=90,
            )
            start_out = "\n".join(p for p in (start.stdout, start.stderr) if p).strip()
            if start_out:
                log.append(start_out)
            if start.returncode != 0:
                return (
                    False,
                    self._state_error(
                        WaydroidState.STOPPED,
                        "Could not start the Waydroid session: "
                        + (start_out or f"exit code {start.returncode}"),
                        log,
                    ),
                    log,
                )
        except subprocess.TimeoutExpired:
            state2, detail2, log2 = self.probe_state()
            log.extend(log2)
            if state2 is WaydroidState.RUNNING:
                return True, None, log
            return (
                False,
                self._state_error(
                    WaydroidState.STOPPED,
                    "Starting the Waydroid session timed out and it is "
                    f"still not running. {detail2}",
                    log,
                ),
                log,
            )
        except OSError as e:
            return (
                False,
                self._state_error(
                    WaydroidState.STOPPED,
                    f"Could not run 'waydroid session start': {e}",
                    log,
                ),
                log,
            )

        state2, detail2, log2 = self.probe_state()
        log.extend(log2)
        if state2 is WaydroidState.RUNNING:
            return True, None, log
        return (
            False,
            self._state_error(
                WaydroidState.STOPPED,
                "'waydroid session start' finished but the session is "
                f"still not running. {detail2}",
                log,
            ),
            log,
        )

    def list_apps(self) -> Tuple[List[WaydroidApp], Optional[BackendResult]]:
        """List installed Android apps: (apps, None) or ([], error)."""
        ok, err, log = self._ensure_running()
        if not ok:
            return [], err
        waydroid = self._binary()
        try:
            r = subprocess.run(
                [waydroid, "app", "list"], capture_output=True, text=True, timeout=60
            )
        except subprocess.TimeoutExpired:
            return [], BackendResult(
                success=False,
                message="Listing Android apps timed out.",
                error="'waydroid app list' timed out after 60s.",
                error_code="list_failed",
                log=log,
            )
        except OSError as e:
            return [], BackendResult(
                success=False,
                message="Could not list Android apps.",
                error=str(e),
                error_code="list_failed",
                log=log,
            )
        if r.returncode != 0:
            detail = (r.stderr or r.stdout or "").strip() or f"exit code {r.returncode}"
            return [], BackendResult(
                success=False,
                message="Could not list Android apps.",
                error=detail,
                error_code="list_failed",
                log=log + [f"waydroid app list failed: {detail}"],
            )
        return parse_app_list(r.stdout or ""), None

    def discover(self) -> List[ApplicationRecord]:
        """Already-installed Waydroid apps as library records."""
        apps, err = self.list_apps()
        if err is not None:
            return []
        return [
            ApplicationRecord(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"waydroid:{app.package_name}")),
                name=app.name,
                platform="android",
                backend="waydroid",
                install_path="",
                launch_command=app.package_name,
                status="installed",
                settings={"package_name": app.package_name, "categories": app.categories},
                notes=f"Android package {app.package_name} (discovered in Waydroid).",
            )
            for app in apps
        ]

    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        if info.format in (Format.XAPK, Format.APKS):
            return BackendResult(
                success=False,
                message=(
                    f"{info.format.value.upper()} split packages cannot be "
                    "installed by the Waydroid CLI."
                ),
                error=(
                    "'waydroid app install' accepts a single .apk only. "
                    "Extract the base APK from the split package and install "
                    "that, or install the app from an app store inside Waydroid."
                ),
                error_code="unsupported_split_package",
                log=[f"Refused split package: {info.path}"],
            )
        if not Path(info.path).is_file():
            return BackendResult(
                success=False,
                message="APK file not found.",
                error=f"No such file: {info.path}",
                error_code="installer_missing",
            )

        if progress_cb:
            progress_cb(10, "Checking Waydroid…")
        ok, err, log = self._ensure_running()
        if not ok:
            return err

        before, before_err = self.list_apps()
        if before_err is not None:
            log.append(
                "Could not list apps before install "
                f"({before_err.error or before_err.message}); "
                "package identification may rely on the app name."
            )
            before = []
        before_packages = {a.package_name for a in before}

        waydroid = self._binary()
        cmd = [waydroid, "app", "install", str(info.path)]
        if progress_cb:
            progress_cb(30, "Installing APK via Waydroid…")
        log.append(f"Command: {' '.join(cmd)}")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return BackendResult(
                success=False,
                message="APK installation timed out.",
                error="'waydroid app install' timed out after 300s.",
                error_code="install_failed",
                log=log,
            )
        except OSError as e:
            return BackendResult(
                success=False,
                message="APK installation could not be started.",
                error=str(e),
                error_code="install_failed",
                log=log,
            )
        out = "\n".join(p for p in (r.stdout, r.stderr) if p).strip()
        if out:
            log.append(out)
        if r.returncode != 0 or _INSTALL_FAILURE_RE.search(out):
            return BackendResult(
                success=False,
                message="APK installation failed.",
                error=out or f"'waydroid app install' exited with code {r.returncode}.",
                error_code="install_failed",
                log=log,
            )

        if progress_cb:
            progress_cb(80, "Identifying installed package…")
        after, after_err = self.list_apps()
        matched: Optional[WaydroidApp] = None
        if after_err is None:
            new_apps = [a for a in after if a.package_name not in before_packages]
            if len(new_apps) == 1:
                matched = new_apps[0]
            elif len(new_apps) > 1:
                matched = find_app(new_apps, display_name=info.display_name) or new_apps[0]
                log.append(
                    "Multiple new packages appeared ("
                    + ", ".join(a.package_name for a in new_apps)
                    + f"); recorded {matched.package_name}."
                )
            else:
                matched = find_app(after, display_name=info.display_name)
        else:
            log.append(
                "Could not list apps after install "
                f"({after_err.error or after_err.message})."
            )

        if matched is not None:
            record = ApplicationRecord(
                id=str(uuid.uuid4()),
                name=matched.name or info.display_name,
                platform="android",
                backend="waydroid",
                install_path="",
                launch_command=matched.package_name,
                original_installer=str(info.path),
                status="installed",
                settings={"package_name": matched.package_name, "categories": matched.categories},
                notes=f"Android package {matched.package_name}, installed via Waydroid.",
            )
            if progress_cb:
                progress_cb(100, "Installation complete")
            return BackendResult(
                success=True,
                message=f"Installed {record.name} ({matched.package_name}) via Waydroid.",
                record=record,
                log=log,
            )

        record = ApplicationRecord(
            id=str(uuid.uuid4()),
            name=info.display_name,
            platform="android",
            backend="waydroid",
            install_path="",
            launch_command="",
            original_installer=str(info.path),
            status="installed",
            settings={"package_name": None},
            notes=(
                "Installed via Waydroid, but UAR could not identify the "
                "package name from 'waydroid app list'. Launching opens "
                "the full Android UI; use 'Refresh Android apps' in the "
                "library to import it by package name."
            ),
        )
        if progress_cb:
            progress_cb(100, "Installed (package name not identified)")
        return BackendResult(
            success=True,
            message=(
                f"Installed {info.display_name} via Waydroid, but its package "
                "name could not be identified. Launching will open the full "
                "Android UI."
            ),
            record=record,
            log=log,
            error_code="package_unknown",
        )

    def show_full_ui(self) -> BackendResult:
        """Open the full Android UI (``waydroid show-full-ui``)."""
        ok, err, log = self._ensure_running()
        if not ok:
            return err
        waydroid = self._binary()
        try:
            subprocess.Popen(
                [waydroid, "show-full-ui"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as e:
            return BackendResult(
                success=False,
                message="Could not open the Android UI.",
                error=str(e),
                error_code="show_full_ui_failed",
                log=log,
            )
        return BackendResult(
            success=True,
            message="Opened the full Android UI.",
            log=log + ["Command: waydroid show-full-ui"],
        )

    def _resolve_package(self, record: ApplicationRecord) -> Tuple[Optional[str], List[str]]:
        """Package name for a record, resolving legacy display-name records."""
        log: List[str] = []
        stored = (record.settings or {}).get("package_name")
        if is_package_name(stored):
            return stored.strip(), log
        if is_package_name(record.launch_command):
            return record.launch_command.strip(), log
        apps, err = self.list_apps()
        if err is not None:
            log.append(
                "Could not resolve package name for legacy record "
                f"'{record.name}': {err.error or err.message}"
            )
            return None, log
        match = find_app(apps, display_name=record.name) or find_app(
            apps, display_name=record.launch_command
        )
        if match:
            log.append(f"Resolved legacy record '{record.name}' to package {match.package_name}.")
            return match.package_name, log
        log.append(f"No installed Android app matches '{record.name}'; package name unknown.")
        return None, log

    def launch(self, record: ApplicationRecord) -> BackendResult:
        package, resolve_log = self._resolve_package(record)
        if not package:
            result = self.show_full_ui()
            if result.success:
                return BackendResult(
                    success=True,
                    message=(
                        f"UAR does not know the package name for "
                        f"'{record.name}', so it opened the full Android UI "
                        "instead. Use 'Refresh Android apps' to import it "
                        "by package name."
                    ),
                    error_code="launch_fallback_full_ui",
                    log=resolve_log + result.log,
                )
            result.log = resolve_log + result.log
            return result

        ok, err, log = self._ensure_running()
        log = resolve_log + log
        if not ok:
            err.log = log + err.log
            return err
        waydroid = self._binary()
        cmd = [waydroid, "app", "launch", package]
        log.append(f"Command: {' '.join(cmd)}")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            return BackendResult(
                success=True,
                message=f"Launched {record.name} ({package}).",
                log=log + ["Launch command still running after 30s; assuming the app opened."],
            )
        except OSError as e:
            launch_error = str(e)
            r = None
        else:
            launch_error = "\n".join(p for p in (r.stdout, r.stderr) if p).strip()
            if r.returncode == 0:
                return BackendResult(
                    success=True,
                    message=f"Launched {record.name} ({package}).",
                    log=log + ([launch_error] if launch_error else []),
                )
            if not launch_error:
                launch_error = f"'waydroid app launch' exited with code {r.returncode}."

        fallback = self.show_full_ui()
        if fallback.success:
            return BackendResult(
                success=True,
                message=(
                    f"Launching {record.name} ({package}) failed, so UAR "
                    "opened the full Android UI instead."
                ),
                error=launch_error,
                error_code="launch_failed_fallback_full_ui",
                log=log + [launch_error] + fallback.log,
            )
        return BackendResult(
            success=False,
            message=f"Could not launch {record.name} ({package}).",
            error=launch_error,
            error_code="launch_failed",
            log=log + [launch_error] + fallback.log,
        )

    def uninstall(self, record: ApplicationRecord) -> BackendResult:
        package, resolve_log = self._resolve_package(record)
        if not package:
            return BackendResult(
                success=False,
                message=(
                    f"UAR does not know the package name for '{record.name}', "
                    "so it cannot uninstall it from Waydroid."
                ),
                error=(
                    "Use 'Refresh Android apps' to import the app by package "
                    "name first, or remove it inside the Android UI. "
                    "UAR will not guess a package name from a display name."
                ),
                error_code="package_unknown",
                log=resolve_log,
            )

        ok, err, log = self._ensure_running()
        log = resolve_log + log
        if not ok:
            err.log = log + err.log
            return err
        waydroid = self._binary()
        cmd = [waydroid, "app", "remove", package]
        log.append(f"Command: {' '.join(cmd)}")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            return BackendResult(
                success=False,
                message=f"Uninstalling {record.name} timed out.",
                error="'waydroid app remove' timed out after 120s.",
                error_code="uninstall_failed",
                log=log,
            )
        except OSError as e:
            return BackendResult(
                success=False,
                message=f"Could not uninstall {record.name}.",
                error=str(e),
                error_code="uninstall_failed",
                log=log,
            )
        out = "\n".join(p for p in (r.stdout, r.stderr) if p).strip()
        if out:
            log.append(out)
        if r.returncode != 0:
            return BackendResult(
                success=False,
                message=f"Could not uninstall {record.name} ({package}).",
                error=out or f"'waydroid app remove' exited with code {r.returncode}.",
                error_code="uninstall_failed",
                log=log,
            )

        apps, list_err = self.list_apps()
        if list_err is None and any(a.package_name == package for a in apps):
            return BackendResult(
                success=False,
                message=f"{record.name} ({package}) is still installed in Waydroid.",
                error="'waydroid app remove' reported success but the package is still listed.",
                error_code="uninstall_failed",
                log=log,
            )
        return BackendResult(
            success=True,
            message=f"Removed {record.name} ({package}) from Waydroid.",
            log=log,
        )

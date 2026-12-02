"""Waydroid backend for Android applications."""

from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path
from typing import List, Optional

from src.backends.base import Backend, BackendResult
from src.database.db import ApplicationRecord
from src.installers.detector import Format, InstallerInfo
from src.system.deps import BackendStatus, DependencyChecker


class WaydroidBackend(Backend):
    name = "waydroid"

    def __init__(self) -> None:
        self.checker = DependencyChecker()

    def status(self) -> BackendStatus:
        return self.checker.check_waydroid()

    def can_handle(self, info: InstallerInfo) -> bool:
        return info.platform == "android" and info.format in (Format.APK, Format.XAPK, Format.APKS)

    def _ensure_running(self) -> tuple[bool, str]:
        waydroid = shutil.which("waydroid")
        if not waydroid:
            return False, "Waydroid binary not found"
        # Check status
        r = subprocess.run([waydroid, "status"], capture_output=True, text=True, timeout=15)
        out = (r.stdout or "") + (r.stderr or "")
        if "RUNNING" in out.upper():
            return True, "Container running"
        # Try to start (user permission expected in GUI)
        start = subprocess.run([waydroid, "session", "start"], capture_output=True, text=True, timeout=60)
        if start.returncode == 0:
            return True, "Container started"
        return False, f"Could not start Waydroid session: {start.stderr or start.stdout}"

    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        st = self.status()
        if not st.available:
            return BackendResult(
                success=False,
                message="Waydroid is not available on this system.",
                error=st.message,
                log=[st.message] + st.limitations,
            )

        ok, msg = self._ensure_running()
        log = [msg]
        if not ok:
            return BackendResult(
                success=False,
                message="Waydroid container is not running.",
                error=msg,
                log=log + [
                    "Try: waydroid session start",
                    "Or complete initial setup: sudo waydroid init",
                ],
            )

        waydroid = shutil.which("waydroid")
        if progress_cb:
            progress_cb(20, "Installing APK via Waydroid…")

        # waydroid app install
        cmd = [waydroid, "app", "install", str(info.path)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            log.append(f"Command: {' '.join(cmd)}")
            log.append(r.stdout or "")
            log.append(r.stderr or "")
            if r.returncode != 0:
                return BackendResult(
                    success=False,
                    message="APK installation failed.",
                    error=r.stderr or r.stdout or "Unknown error",
                    log=log,
                )

            app_id = str(uuid.uuid4())
            record = ApplicationRecord(
                id=app_id,
                name=info.display_name,
                platform="android",
                backend="waydroid",
                install_path="",  # managed by Waydroid
                launch_command=info.display_name,  # package name ideally; best-effort
                original_installer=str(info.path),
                backend_version=st.version,
                status="installed",
                notes="Installed via Waydroid. Launch may require package name refinement.",
            )
            if progress_cb:
                progress_cb(100, "Installation complete")
            return BackendResult(
                success=True,
                message=f"Installed {info.display_name} via Waydroid.",
                record=record,
                log=log,
            )
        except subprocess.TimeoutExpired:
            return BackendResult(success=False, message="Installation timed out", error="Timeout", log=log)
        except Exception as e:
            return BackendResult(success=False, message="Installation error", error=str(e), log=log)

    def launch(self, record: ApplicationRecord) -> BackendResult:
        waydroid = shutil.which("waydroid")
        if not waydroid:
            return BackendResult(success=False, message="Waydroid not found")
        ok, msg = self._ensure_running()
        if not ok:
            return BackendResult(success=False, message=msg)
        # Best effort: waydroid app launch <package>
        target = record.launch_command
        try:
            subprocess.Popen([waydroid, "app", "launch", target], start_new_session=True)
            return BackendResult(success=True, message=f"Launch requested for {record.name}")
        except Exception as e:
            return BackendResult(success=False, message="Launch failed", error=str(e))

    def uninstall(self, record: ApplicationRecord) -> BackendResult:
        waydroid = shutil.which("waydroid")
        if not waydroid:
            return BackendResult(success=False, message="Waydroid not found")
        # Requires package name; we store best-effort name
        try:
            r = subprocess.run(
                [waydroid, "app", "remove", record.launch_command],
                capture_output=True, text=True, timeout=60,
            )
            if r.returncode == 0:
                return BackendResult(success=True, message=f"Removed {record.name}")
            return BackendResult(
                success=False,
                message="Uninstall may have failed (check package name).",
                error=r.stderr or r.stdout,
            )
        except Exception as e:
            return BackendResult(success=False, message="Uninstall error", error=str(e))

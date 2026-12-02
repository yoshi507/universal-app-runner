"""Wine backend for Windows applications."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import List, Optional

from src.backends.base import Backend, BackendResult
from src.core.config import get_config
from src.database.db import ApplicationRecord
from src.installers.detector import Format, InstallerInfo
from src.system.deps import BackendStatus, DependencyChecker


class WineBackend(Backend):
    name = "wine"

    def __init__(self) -> None:
        self.checker = DependencyChecker()
        self.cfg = get_config()

    def status(self) -> BackendStatus:
        return self.checker.check_wine()

    def can_handle(self, info: InstallerInfo) -> bool:
        return info.platform == "windows" and info.format in (Format.EXE, Format.MSI)

    def _wine_bin(self) -> Optional[str]:
        return shutil.which("wine") or shutil.which("wine64")

    def _create_prefix(self, app_id: str) -> Path:
        prefix = self.cfg.prefixes_dir / app_id
        prefix.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix)
        env["WINEARCH"] = self.cfg.get("wine_arch", "win64")
        # Initialize quietly
        wine = self._wine_bin()
        if wine:
            subprocess.run(
                [wine, "wineboot", "--init"],
                env=env, capture_output=True, timeout=120,
            )
        return prefix

    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        wine = self._wine_bin()
        if not wine:
            return BackendResult(
                success=False,
                message="Wine is not installed.",
                error="Install Wine first (Compatibility tab or your package manager).",
            )

        app_id = str(uuid.uuid4())
        prefix = self._create_prefix(app_id)
        env = os.environ.copy()
        env["WINEPREFIX"] = str(prefix)
        env["WINEARCH"] = self.cfg.get("wine_arch", "win64")
        log: List[str] = [f"Using Wine: {wine}", f"Prefix: {prefix}"]

        try:
            if progress_cb:
                progress_cb(10, "Initialising Wine prefix…")

            if info.format == Format.MSI:
                cmd = [wine, "msiexec", "/i", str(info.path)]
            else:
                cmd = [wine, str(info.path)]

            log.append(f"Running: {' '.join(cmd)}")
            if progress_cb:
                progress_cb(30, "Launching installer (this may take a while)…")

            # We do not auto-run without user confirmation in the GUI layer.
            # Here we prepare and return a record that can be launched later,
            # or optionally run the installer.
            # For safety in automated contexts we record the intent.
            record = ApplicationRecord(
                id=app_id,
                name=info.display_name,
                platform="windows",
                backend="wine",
                install_path=str(prefix),
                launch_command=str(info.path),  # original for re-run / or discover later
                original_installer=str(info.path),
                wine_prefix=str(prefix),
                backend_version=self.status().version,
                status="pending_install",
                notes="Installer prepared. Run from library to complete installation under Wine.",
            )

            # Optional: actually start the installer process (non-blocking)
            # Guis should confirm first.
            if progress_cb:
                progress_cb(100, "Prefix ready. Installer can be launched.")

            return BackendResult(
                success=True,
                message=f"Wine prefix created for {info.display_name}. Launch the installer from the library to complete setup.",
                record=record,
                log=log,
            )
        except Exception as e:
            return BackendResult(success=False, message="Installation failed", error=str(e), log=log)

    def launch(self, record: ApplicationRecord) -> BackendResult:
        wine = self._wine_bin()
        if not wine:
            return BackendResult(success=False, message="Wine not available", error="Wine binary missing")

        env = os.environ.copy()
        if record.wine_prefix:
            env["WINEPREFIX"] = record.wine_prefix
        env["WINEARCH"] = self.cfg.get("wine_arch", "win64")

        target = record.launch_command or record.original_installer
        if not target or not Path(target).exists():
            return BackendResult(
                success=False,
                message="No valid executable path recorded for this application.",
                error="Missing launch target",
            )

        try:
            subprocess.Popen([wine, target], env=env, start_new_session=True)
            return BackendResult(success=True, message=f"Launched {record.name}")
        except Exception as e:
            return BackendResult(success=False, message="Launch failed", error=str(e))

    def uninstall(self, record: ApplicationRecord) -> BackendResult:
        # Remove prefix if it belongs to us
        if record.wine_prefix:
            prefix = Path(record.wine_prefix)
            if prefix.exists() and str(self.cfg.prefixes_dir) in str(prefix):
                try:
                    shutil.rmtree(prefix)
                    return BackendResult(success=True, message=f"Removed Wine prefix for {record.name}")
                except OSError as e:
                    return BackendResult(success=False, message="Could not remove prefix", error=str(e))
        return BackendResult(success=True, message="No prefix to remove (or already cleaned)")

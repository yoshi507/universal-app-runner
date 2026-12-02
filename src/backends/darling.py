"""Darling backend for macOS applications (limited)."""

from __future__ import annotations

import shutil
from typing import List

from src.backends.base import Backend, BackendResult
from src.database.db import ApplicationRecord
from src.installers.detector import Format, InstallerInfo
from src.system.deps import BackendStatus, DependencyChecker


class DarlingBackend(Backend):
    name = "darling"

    def __init__(self) -> None:
        self.checker = DependencyChecker()

    def status(self) -> BackendStatus:
        return self.checker.check_darling()

    def can_handle(self, info: InstallerInfo) -> bool:
        return info.platform == "macos"

    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        st = self.status()
        limitations = st.limitations or [
            "Darling is an incomplete macOS compatibility layer.",
            "Many applications will not run or install correctly.",
        ]
        if not st.available:
            return BackendResult(
                success=False,
                message="Darling is not installed or not usable.",
                error=st.message,
                log=[st.message] + limitations,
            )

        # Explicit honesty: we do not pretend installation succeeded.
        return BackendResult(
            success=False,
            message="macOS application installation via Darling is not fully supported in this version.",
            error="Unsupported or incomplete",
            log=[
                f"Detected format: {info.format.value}",
                "Darling does not provide reliable installation for .dmg / .pkg / most .app bundles.",
                "If you have a simple Mach-O binary known to work with Darling, you can try launching it manually.",
            ] + limitations,
        )

    def launch(self, record: ApplicationRecord) -> BackendResult:
        return BackendResult(
            success=False,
            message="Launching macOS applications through UAR is limited.",
            error="Darling support is experimental and incomplete.",
        )

    def uninstall(self, record: ApplicationRecord) -> BackendResult:
        return BackendResult(success=True, message="No Darling-managed resources to remove.")

"""Common backend interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.database.db import ApplicationRecord
from src.installers.detector import InstallerInfo
from src.system.deps import BackendStatus


@dataclass
class BackendResult:
    success: bool
    message: str
    record: Optional[ApplicationRecord] = None
    log: List[str] = field(default_factory=list)
    error: Optional[str] = None
    #: Machine-readable reason, e.g. "waydroid_absent",
    #: "waydroid_not_initialised", "waydroid_session_stopped",
    #: "install_failed", "launch_failed_fallback_full_ui".  Lets the UI
    #: react to distinct states instead of parsing message text.
    error_code: Optional[str] = None
    #: Optional structured payload (e.g. discovered apps).
    data: Any = None


class Backend(ABC):
    name: str = "base"

    @abstractmethod
    def status(self) -> BackendStatus:
        ...

    @abstractmethod
    def can_handle(self, info: InstallerInfo) -> bool:
        ...

    @abstractmethod
    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        ...

    @abstractmethod
    def launch(self, record: ApplicationRecord) -> BackendResult:
        ...

    @abstractmethod
    def uninstall(self, record: ApplicationRecord) -> BackendResult:
        ...

    def discover(self) -> List[ApplicationRecord]:
        """Optional: discover already-installed apps managed by this backend."""
        return []

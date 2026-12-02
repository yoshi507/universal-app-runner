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

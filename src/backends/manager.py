"""Backend manager – selects and coordinates backends."""

from __future__ import annotations

from typing import Dict, List, Optional

from src.backends.base import Backend, BackendResult
from src.backends.darling import DarlingBackend
from src.backends.waydroid import WaydroidBackend
from src.backends.wine import WineBackend
from src.installers.detector import InstallerInfo
from src.system.deps import BackendStatus


class BackendManager:
    def __init__(self) -> None:
        self.backends: Dict[str, Backend] = {
            "wine": WineBackend(),
            "waydroid": WaydroidBackend(),
            "darling": DarlingBackend(),
        }

    def get(self, name: str) -> Optional[Backend]:
        return self.backends.get(name)

    def select_for(self, info: InstallerInfo) -> Optional[Backend]:
        for b in self.backends.values():
            if b.can_handle(info):
                return b
        return None

    def status_all(self) -> Dict[str, BackendStatus]:
        return {name: b.status() for name, b in self.backends.items()}

    def install(self, info: InstallerInfo, progress_cb=None) -> BackendResult:
        backend = self.select_for(info)
        if not backend:
            return BackendResult(
                success=False,
                message=f"No backend available for {info.format.value}",
                error="Unsupported format",
            )
        return backend.install(info, progress_cb=progress_cb)

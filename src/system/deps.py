"""Dependency and backend availability checks."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .distro import DistroFamily, detect_distribution, get_package_manager


@dataclass
class BackendStatus:
    name: str
    available: bool
    version: Optional[str] = None
    path: Optional[str] = None
    message: str = ""
    can_install: bool = False
    install_packages: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)


class DependencyChecker:
    def __init__(self) -> None:
        self.distro = detect_distribution()
        self.pm = get_package_manager()

    def check_wine(self) -> BackendStatus:
        wine = shutil.which("wine") or shutil.which("wine64")
        if not wine:
            pkgs = {
                DistroFamily.DEBIAN: ["wine", "wine64", "winetricks"],
                DistroFamily.FEDORA: ["wine", "winetricks"],
                DistroFamily.ARCH: ["wine", "winetricks"],
            }.get(self.distro.family, ["wine"])
            return BackendStatus(
                name="Wine",
                available=False,
                message="Wine is not installed.",
                can_install=bool(self.pm.binary),
                install_packages=pkgs,
                limitations=["Compatibility varies per application."],
            )
        version = self._run_version([wine, "--version"])
        return BackendStatus(
            name="Wine",
            available=True,
            version=version,
            path=wine,
            message=f"Wine {version or 'found'}",
            limitations=["Not a security sandbox.", "Some apps need extra DLLs or configuration."],
        )

    def check_proton(self) -> BackendStatus:
        # Proton is usually under Steam
        candidates = [
            Path.home() / ".steam/steam/steamapps/common/Proton*",
            Path.home() / ".local/share/Steam/steamapps/common/Proton*",
        ]
        # Simple presence check
        found = False
        version = None
        for pattern in candidates:
            import glob
            matches = glob.glob(str(pattern))
            if matches:
                found = True
                version = Path(matches[0]).name
                break
        return BackendStatus(
            name="Proton",
            available=found,
            version=version,
            message="Proton found via Steam" if found else "Proton not detected (install via Steam).",
            can_install=False,
            limitations=["Requires Steam installation."],
        )

    def check_waydroid(self) -> BackendStatus:
        waydroid = shutil.which("waydroid")
        if not waydroid:
            pkgs = {
                DistroFamily.DEBIAN: ["waydroid"],
                DistroFamily.ARCH: ["waydroid"],
                DistroFamily.FEDORA: ["waydroid"],
            }.get(self.distro.family, [])
            return BackendStatus(
                name="Waydroid",
                available=False,
                message="Waydroid is not installed.",
                can_install=bool(pkgs and self.pm.binary),
                install_packages=pkgs,
                limitations=[
                    "Requires compatible kernel (binder, ashmem or equivalent).",
                    "Best with Wayland session.",
                    "Not all Android apps work.",
                ],
            )
        version = self._run_version([waydroid, "--version"]) or self._run_version([waydroid, "status"])
        # Check container status
        status_out = self._run([waydroid, "status"]) or ""
        running = "RUNNING" in status_out.upper() or "Container: RUNNING" in status_out
        msg = f"Waydroid {version or 'found'}"
        if not running:
            msg += " (container not running)"
        return BackendStatus(
            name="Waydroid",
            available=True,
            version=version,
            path=waydroid,
            message=msg,
            limitations=[
                "Kernel and session requirements apply.",
                "Some APKs (especially with native code or Google services) may fail.",
            ],
        )

    def check_darling(self) -> BackendStatus:
        darling = shutil.which("darling")
        if not darling:
            return BackendStatus(
                name="Darling",
                available=False,
                message="Darling is not installed.",
                can_install=False,  # Usually built from source / special packages
                limitations=[
                    "Darling is an incomplete macOS compatibility layer.",
                    "Many macOS applications will not run.",
                    "Installation is non-trivial on most distributions.",
                ],
            )
        version = self._run_version([darling, "--version"])
        return BackendStatus(
            name="Darling",
            available=True,
            version=version,
            path=darling,
            message=f"Darling {version or 'found'} (experimental)",
            limitations=[
                "Incomplete compatibility – expect many apps to fail.",
                "Not a production macOS replacement.",
            ],
        )

    def all_backends(self) -> Dict[str, BackendStatus]:
        return {
            "wine": self.check_wine(),
            "proton": self.check_proton(),
            "waydroid": self.check_waydroid(),
            "darling": self.check_darling(),
        }

    @staticmethod
    def _run(cmd: list) -> Optional[str]:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return (r.stdout or r.stderr or "").strip()
        except Exception:
            return None

    @staticmethod
    def _run_version(cmd: list) -> Optional[str]:
        out = DependencyChecker._run(cmd)
        if out:
            # Take first line, clean
            return out.splitlines()[0].strip()[:80]
        return None

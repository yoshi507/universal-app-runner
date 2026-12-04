"""Dependency and backend availability checks."""

from __future__ import annotations

import glob
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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
    setup_notes: List[str] = field(default_factory=list)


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
        candidates = [
            str(Path.home() / ".steam/steam/steamapps/common/Proton*"),
            str(Path.home() / ".local/share/Steam/steamapps/common/Proton*"),
        ]
        found = False
        version = None
        for pattern in candidates:
            matches = glob.glob(pattern)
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
                setup_notes=[
                    "After install you may need: sudo waydroid init",
                    "Then: waydroid session start",
                ],
            )
        version = self._run_version([waydroid, "--version"]) or self._run_version([waydroid, "status"])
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
            setup_notes=[] if running else [
                "Start the session: waydroid session start",
                "First-time setup may require: sudo waydroid init",
            ],
        )

    def check_darling(self) -> BackendStatus:
        darling = shutil.which("darling")
        if not darling:
            return BackendStatus(
                name="Darling",
                available=False,
                message="Darling is not installed.",
                can_install=False,
                install_packages=[],
                limitations=[
                    "Darling is an incomplete macOS compatibility layer.",
                    "Many macOS applications will not run.",
                    "Installation is non-trivial on most distributions (often built from source).",
                ],
                setup_notes=[
                    "See https://github.com/darlinghq/darling for build/install instructions.",
                    "UAR will not claim a successful macOS install when Darling cannot run the app.",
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

    def install_packages(self, packages: List[str]) -> Tuple[bool, str]:
        """Install packages via the distro package manager (pkexec). Never silent."""
        if not packages:
            return False, "No packages specified."
        cmd = self.pm.install_command(packages, as_root=True)
        if not cmd:
            return False, "No supported package manager found for this distribution."
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            if r.returncode == 0:
                return True, f"Installed: {', '.join(packages)}"
            err = (r.stderr or r.stdout or "").strip() or f"exit code {r.returncode}"
            return False, err
        except subprocess.TimeoutExpired:
            return False, "Package installation timed out."
        except FileNotFoundError:
            return False, "Could not run package manager (pkexec/apt/dnf/pacman missing)."
        except Exception as e:
            return False, str(e)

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
            return out.splitlines()[0].strip()[:80]
        return None

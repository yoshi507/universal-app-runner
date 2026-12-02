"""Linux distribution and package manager detection."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional, Tuple


class DistroFamily(Enum):
    DEBIAN = "debian"
    FEDORA = "fedora"
    ARCH = "arch"
    SUSE = "suse"
    UNKNOWN = "unknown"


@dataclass
class Distribution:
    name: str
    id: str
    version: str
    family: DistroFamily
    pretty_name: str


def detect_distribution() -> Distribution:
    """Parse /etc/os-release."""
    data = {}
    os_release = Path("/etc/os-release")
    if os_release.exists():
        with open(os_release, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    data[k] = v.strip('"')

    os_id = data.get("ID", "unknown").lower()
    id_like = data.get("ID_LIKE", "").lower()

    if os_id in ("debian", "ubuntu", "linuxmint", "pop", "elementary", "zorin") or "debian" in id_like or "ubuntu" in id_like:
        family = DistroFamily.DEBIAN
    elif os_id in ("fedora", "rhel", "centos", "rocky", "almalinux") or "fedora" in id_like or "rhel" in id_like:
        family = DistroFamily.FEDORA
    elif os_id in ("arch", "manjaro", "endeavouros", "garuda") or "arch" in id_like:
        family = DistroFamily.ARCH
    elif os_id in ("opensuse", "opensuse-tumbleweed", "suse") or "suse" in id_like:
        family = DistroFamily.SUSE
    else:
        family = DistroFamily.UNKNOWN

    return Distribution(
        name=data.get("NAME", "Unknown"),
        id=os_id,
        version=data.get("VERSION_ID", ""),
        family=family,
        pretty_name=data.get("PRETTY_NAME", data.get("NAME", "Unknown Linux")),
    )


class PackageManager:
    """Abstract helper for installing packages with user consent."""

    def __init__(self, family: DistroFamily) -> None:
        self.family = family

    def is_available(self) -> bool:
        return bool(self.binary)

    @property
    def binary(self) -> Optional[str]:
        mapping = {
            DistroFamily.DEBIAN: "apt-get",
            DistroFamily.FEDORA: "dnf",
            DistroFamily.ARCH: "pacman",
            DistroFamily.SUSE: "zypper",
        }
        bin_name = mapping.get(self.family)
        return shutil.which(bin_name) if bin_name else None

    def install_command(self, packages: List[str], as_root: bool = True) -> List[str]:
        """Return argv list for installing packages (never a shell string)."""
        if not packages:
            return []
        if self.family == DistroFamily.DEBIAN:
            cmd = ["apt-get", "install", "-y"] + packages
        elif self.family == DistroFamily.FEDORA:
            cmd = ["dnf", "install", "-y"] + packages
        elif self.family == DistroFamily.ARCH:
            cmd = ["pacman", "-S", "--noconfirm"] + packages
        elif self.family == DistroFamily.SUSE:
            cmd = ["zypper", "install", "-y"] + packages
        else:
            return []
        if as_root:
            return ["pkexec"] + cmd  # or sudo - prefer pkexec for GUI
        return cmd

    def check_installed(self, package: str) -> bool:
        """Best-effort check if a package is installed."""
        if self.family == DistroFamily.DEBIAN:
            r = subprocess.run(
                ["dpkg-query", "-W", "-f=${Status}", package],
                capture_output=True, text=True,
            )
            return r.returncode == 0 and "install ok installed" in r.stdout
        if self.family == DistroFamily.ARCH:
            r = subprocess.run(["pacman", "-Q", package], capture_output=True)
            return r.returncode == 0
        if self.family == DistroFamily.FEDORA:
            r = subprocess.run(["rpm", "-q", package], capture_output=True)
            return r.returncode == 0
        return False


def get_package_manager() -> PackageManager:
    distro = detect_distribution()
    return PackageManager(distro.family)

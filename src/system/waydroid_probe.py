"""Pure parsing helpers for Waydroid CLI output.

Kept dependency-free so both the dependency checker (``src.system.deps``)
and the Waydroid backend can use them without a circular import, and so
they can be unit-tested without a real Waydroid installation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import List, Optional

#: Where Waydroid keeps its images/config on a normal install.
DEFAULT_DATA_DIR = Path("/var/lib/waydroid")

#: Files/dirs that only exist after ``sudo waydroid init`` has run.
_INIT_MARKERS = (
    "waydroid.cfg",
    "images/system.img",
    "lxc/waydroid/config",
    "rootfs",
)

_PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")


class WaydroidState(Enum):
    """Distinct Waydroid states UAR reports honestly instead of one blob error."""

    ABSENT = "absent"                    # no waydroid binary on PATH
    NOT_INITIALISED = "not_initialised"  # binary present, `waydroid init` never run
    STOPPED = "stopped"                  # initialised, session/container not running
    RUNNING = "running"                  # session + container running
    UNKNOWN = "unknown"                  # binary present, status output unrecognised


def is_package_name(value: Optional[str]) -> bool:
    """True if *value* looks like an Android package name (``com.example.app``).

    Display names such as ``"F-Droid"`` or ``"My App"`` return False, which is
    how legacy records (that stored the display name as the launch target)
    are detected.
    """
    return bool(value) and bool(_PACKAGE_RE.match(value.strip()))


def is_initialised(data_dir: Path = DEFAULT_DATA_DIR) -> bool:
    """True if Waydroid init markers exist under *data_dir*."""
    try:
        return any((data_dir / marker).exists() for marker in _INIT_MARKERS)
    except OSError:
        return False


_NOT_INIT_PHRASES = (
    "not initialized",
    "not initialised",
    "not yet initialized",
    "not yet initialised",
    "run waydroid init",
    "run `waydroid init`",
    "please run waydroid init",
    "waydroid is not initialized",
    "waydroid is not initialised",
)


def parse_status_output(text: str) -> WaydroidState:
    """Classify ``waydroid status`` output.

    Real output looks like::

        Session:\tRUNNING
        Container:\tRUNNING
        Vendor type:\tMAINLINE
        IP address:\t192.168.240.112
        Session user:\toliver(1000)
        Wayland display:\twayland-0

    or the same with ``STOPPED``.  Returns UNKNOWN when nothing recognisable
    is present so callers can fall back to filesystem markers / raw output
    instead of guessing.
    """
    if not text or not text.strip():
        return WaydroidState.UNKNOWN
    low = text.lower()
    if any(phrase in low for phrase in _NOT_INIT_PHRASES):
        return WaydroidState.NOT_INITIALISED

    session = _field_value(low, "session")
    container = _field_value(low, "container")

    if session == "running" and container in ("running", None):
        # A running session is what app commands need.  If the container
        # line is present and stopped, the session cannot really serve apps.
        return WaydroidState.RUNNING
    if session == "stopped" or container == "stopped":
        return WaydroidState.STOPPED
    if "session is not started" in low or "container is stopped" in low:
        return WaydroidState.STOPPED
    if "android with user 0 is ready" in low:
        return WaydroidState.RUNNING
    return WaydroidState.UNKNOWN


def _field_value(low_text: str, field_name: str) -> Optional[str]:
    match = re.search(
        rf"^{re.escape(field_name)}\s*:\s*([a-z]+)", low_text, re.MULTILINE
    )
    return match.group(1) if match else None


@dataclass
class WaydroidApp:
    """One entry from ``waydroid app list``."""

    name: str
    package_name: str
    categories: List[str] = field(default_factory=list)


def parse_app_list(text: str) -> List[WaydroidApp]:
    """Parse ``waydroid app list`` output.

    Real output is one block per app::

        Name: F-Droid
        packageName: org.fdroid.fdroid
        categories:
            android.intent.category.LAUNCHER

        Name: Settings
        packageName: com.android.settings
        categories:
            android.intent.category.LAUNCHER

    Tolerates ``Package:``/``package:`` spellings, inline comma-separated
    categories, blank/missing names (falls back to the package name), and
    duplicate packages (first entry wins).  Entries without a package name
    are skipped: they cannot be launched or removed by package.
    """
    apps: List[WaydroidApp] = []
    seen: set = set()
    current: Optional[dict] = None
    in_categories = False

    def flush() -> None:
        if not current:
            return
        package = (current.get("package_name") or "").strip()
        if not package or package in seen:
            return
        seen.add(package)
        apps.append(
            WaydroidApp(
                name=(current.get("name") or "").strip() or package,
                package_name=package,
                categories=list(current.get("categories") or []),
            )
        )

    for raw_line in (text or "").splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            flush()
            current = None
            in_categories = False
            continue

        low = stripped.lower()
        if low.startswith("name:"):
            # A new Name: line starts a new block even without a blank line.
            if current and current.get("package_name"):
                flush()
                current = None
            if current is None:
                current = {"name": "", "package_name": "", "categories": []}
            current["name"] = stripped.split(":", 1)[1].strip()
            in_categories = False
        elif low.startswith(("packagename:", "package name:", "package:")):
            if current is None:
                current = {"name": "", "package_name": "", "categories": []}
            current["package_name"] = stripped.split(":", 1)[1].strip()
            in_categories = False
        elif low.startswith("categories:"):
            if current is None:
                current = {"name": "", "package_name": "", "categories": []}
            rest = stripped.split(":", 1)[1].strip()
            if rest:
                current["categories"].extend(
                    c.strip() for c in rest.split(",") if c.strip()
                )
                in_categories = False
            else:
                in_categories = True
        elif in_categories and current is not None:
            # Indented category lines under a bare "categories:" header.
            current["categories"].append(stripped.lstrip("- ").strip())
        # Anything else (timestamps, warnings) is ignored.

    flush()
    return apps


def find_app(
    apps: List[WaydroidApp],
    *,
    package_name: Optional[str] = None,
    display_name: Optional[str] = None,
) -> Optional[WaydroidApp]:
    """Find an app by exact package name, else by case-insensitive name."""
    if package_name:
        for app in apps:
            if app.package_name == package_name:
                return app
    if display_name:
        wanted = display_name.strip().lower()
        matches = [a for a in apps if a.name.strip().lower() == wanted]
        if len(matches) == 1:
            return matches[0]
    return None

"""Generate and manage .desktop files and icons following XDG."""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path
from typing import Optional

from src.core.config import get_config
from src.database.db import ApplicationRecord
from src.system.waydroid_probe import is_package_name


class DesktopIntegrator:
    def __init__(self) -> None:
        self.cfg = get_config()
        # User applications directory
        self.user_apps = Path.home() / ".local/share/applications"
        self.user_apps.mkdir(parents=True, exist_ok=True)

    def _desktop_filename(self, record: ApplicationRecord) -> str:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in record.name.lower())
        return f"uar-{record.platform}-{safe}-{record.id[:8]}.desktop"

    def create_launcher(self, record: ApplicationRecord, exec_cmd: Optional[str] = None) -> Path:
        """Create a .desktop file for the application."""
        filename = self._desktop_filename(record)
        path = self.user_apps / filename

        # Prefer launching through UAR so we can track history and set env
        # Fallback to direct command if needed.
        if exec_cmd is None:
            # Use a small helper or direct wine/waydroid
            if record.backend == "wine" and record.wine_prefix:
                wine = shutil.which("wine") or "wine"
                exec_cmd = f'env WINEPREFIX="{record.wine_prefix}" {wine} "{record.launch_command}"'
            elif record.backend == "waydroid":
                package = (record.settings or {}).get("package_name") or record.launch_command
                if is_package_name(package):
                    exec_cmd = f"waydroid app launch {shlex.quote(package.strip())}"
                else:
                    # Package unknown (legacy record): open Android itself
                    # rather than launching a display name as a package.
                    exec_cmd = "waydroid show-full-ui"
            else:
                exec_cmd = record.launch_command or "true"

        icon = record.icon_path or "application-x-executable"
        categories = {
            "windows": "Wine;Emulator;",
            "android": "Android;Emulator;",
            "macos": "Emulator;",
        }.get(record.platform, "Utility;")

        content = f"""[Desktop Entry]
Version=1.0
Type=Application
Name={record.name}
Comment=Installed via Universal App Runner ({record.platform})
Exec={exec_cmd}
Icon={icon}
Terminal=false
Categories={categories}
StartupNotify=true
X-UAR-ID={record.id}
X-UAR-Platform={record.platform}
X-UAR-Backend={record.backend}
"""
        path.write_text(content, encoding="utf-8")
        path.chmod(0o644)

        # Also keep a copy under our data dir
        our_copy = self.cfg.desktop_dir / filename
        shutil.copy2(path, our_copy)
        return path

    def remove_launcher(self, record: ApplicationRecord) -> bool:
        filename = self._desktop_filename(record)
        removed = False
        for base in (self.user_apps, self.cfg.desktop_dir):
            p = base / filename
            if p.exists():
                try:
                    p.unlink()
                    removed = True
                except OSError:
                    pass
        # Also try to find by X-UAR-ID
        for p in self.user_apps.glob("uar-*.desktop"):
            try:
                text = p.read_text(encoding="utf-8")
                if f"X-UAR-ID={record.id}" in text:
                    p.unlink()
                    removed = True
            except OSError:
                pass
        return removed

    def install_file_association(self) -> None:
        """Optional: associate common installer extensions with UAR (best-effort)."""
        # Creating a mimeapps.list entry is complex and distro-specific;
        # we document the recommended approach instead of forcing it.
        pass

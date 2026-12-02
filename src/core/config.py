"""Application configuration and paths following XDG Base Directory Specification."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

APP_NAME = "universal-app-runner"
APP_ID = "com.universalapprunner.UAR"
VERSION = "1.0.0"

def _xdg(env: str, default: str) -> Path:
    return Path(os.environ.get(env, default)).expanduser()

class Config:
    """Persistent user configuration."""

    def __init__(self) -> None:
        self.config_dir = _xdg("XDG_CONFIG_HOME", "~/.config") / APP_NAME
        self.data_dir = _xdg("XDG_DATA_HOME", "~/.local/share") / APP_NAME
        self.cache_dir = _xdg("XDG_CACHE_HOME", "~/.cache") / APP_NAME
        self.state_dir = _xdg("XDG_STATE_HOME", "~/.local/state") / APP_NAME

        for d in (self.config_dir, self.data_dir, self.cache_dir, self.state_dir):
            d.mkdir(parents=True, exist_ok=True)

        self.config_file = self.config_dir / "config.json"
        self.db_path = self.data_dir / "applications.db"
        self.icons_dir = self.data_dir / "icons"
        self.prefixes_dir = self.data_dir / "wine-prefixes"
        self.desktop_dir = self.data_dir / "applications"
        self.logs_dir = self.state_dir / "logs"

        self.icons_dir.mkdir(exist_ok=True)
        self.prefixes_dir.mkdir(exist_ok=True)
        self.desktop_dir.mkdir(exist_ok=True)
        self.logs_dir.mkdir(exist_ok=True)

        self._data: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        defaults = {
            "theme": "system",
            "default_windows_backend": "wine",
            "default_wine_version": "system",
            "install_location": str(self.data_dir / "apps"),
            "create_desktop_shortcuts": False,
            "file_associations": True,
            "notifications": True,
            "log_level": "info",
            "wine_arch": "win64",
            "confirm_before_install": True,
        }
        if self.config_file.exists():
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    stored = json.load(f)
                defaults.update(stored)
            except (json.JSONDecodeError, OSError):
                pass
        return defaults

    def save(self) -> None:
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, sort_keys=True)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    def as_dict(self) -> Dict[str, Any]:
        return dict(self._data)

# Global singleton
_config: Optional[Config] = None

def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config

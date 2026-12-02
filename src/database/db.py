"""SQLite-backed application library."""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.config import get_config


@dataclass
class ApplicationRecord:
    id: str
    name: str
    platform: str  # windows | android | macos
    backend: str
    install_path: str
    launch_command: str
    icon_path: Optional[str] = None
    original_installer: Optional[str] = None
    wine_prefix: Optional[str] = None
    backend_version: Optional[str] = None
    installed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    last_launched: Optional[str] = None
    launch_count: int = 0
    settings: Dict[str, Any] = field(default_factory=dict)
    status: str = "installed"  # installed | broken | unsupported
    notes: str = ""

    def to_row(self) -> tuple:
        return (
            self.id,
            self.name,
            self.platform,
            self.backend,
            self.install_path,
            self.launch_command,
            self.icon_path,
            self.original_installer,
            self.wine_prefix,
            self.backend_version,
            self.installed_at,
            self.last_launched,
            self.launch_count,
            json.dumps(self.settings),
            self.status,
            self.notes,
        )

    @classmethod
    def from_row(cls, row: tuple) -> "ApplicationRecord":
        return cls(
            id=row[0],
            name=row[1],
            platform=row[2],
            backend=row[3],
            install_path=row[4],
            launch_command=row[5],
            icon_path=row[6],
            original_installer=row[7],
            wine_prefix=row[8],
            backend_version=row[9],
            installed_at=row[10],
            last_launched=row[11],
            launch_count=row[12] or 0,
            settings=json.loads(row[13] or "{}"),
            status=row[14] or "installed",
            notes=row[15] or "",
        )


class ApplicationDatabase:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        cfg = get_config()
        self.db_path = db_path or cfg.db_path
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._create_schema()

    def _create_schema(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                platform TEXT NOT NULL,
                backend TEXT NOT NULL,
                install_path TEXT NOT NULL,
                launch_command TEXT NOT NULL,
                icon_path TEXT,
                original_installer TEXT,
                wine_prefix TEXT,
                backend_version TEXT,
                installed_at TEXT NOT NULL,
                last_launched TEXT,
                launch_count INTEGER DEFAULT 0,
                settings TEXT DEFAULT '{}',
                status TEXT DEFAULT 'installed',
                notes TEXT DEFAULT ''
            )
        """)
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS launch_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id TEXT NOT NULL,
                launched_at TEXT NOT NULL,
                FOREIGN KEY (app_id) REFERENCES applications(id) ON DELETE CASCADE
            )
        """)
        self._conn.commit()

    def add(self, record: ApplicationRecord) -> ApplicationRecord:
        if not record.id:
            record.id = str(uuid.uuid4())
        self._conn.execute(
            """INSERT OR REPLACE INTO applications
               (id, name, platform, backend, install_path, launch_command,
                icon_path, original_installer, wine_prefix, backend_version,
                installed_at, last_launched, launch_count, settings, status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            record.to_row(),
        )
        self._conn.commit()
        return record

    def get(self, app_id: str) -> Optional[ApplicationRecord]:
        cur = self._conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,))
        row = cur.fetchone()
        return ApplicationRecord.from_row(tuple(row)) if row else None

    def list_all(self, platform: Optional[str] = None) -> List[ApplicationRecord]:
        if platform:
            cur = self._conn.execute(
                "SELECT * FROM applications WHERE platform = ? ORDER BY name COLLATE NOCASE",
                (platform,),
            )
        else:
            cur = self._conn.execute(
                "SELECT * FROM applications ORDER BY name COLLATE NOCASE"
            )
        return [ApplicationRecord.from_row(tuple(r)) for r in cur.fetchall()]

    def search(self, query: str) -> List[ApplicationRecord]:
        q = f"%{query}%"
        cur = self._conn.execute(
            "SELECT * FROM applications WHERE name LIKE ? OR notes LIKE ? ORDER BY name COLLATE NOCASE",
            (q, q),
        )
        return [ApplicationRecord.from_row(tuple(r)) for r in cur.fetchall()]

    def remove(self, app_id: str) -> bool:
        cur = self._conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        self._conn.commit()
        return cur.rowcount > 0

    def record_launch(self, app_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            "UPDATE applications SET last_launched = ?, launch_count = launch_count + 1 WHERE id = ?",
            (now, app_id),
        )
        self._conn.execute(
            "INSERT INTO launch_history (app_id, launched_at) VALUES (?, ?)",
            (app_id, now),
        )
        self._conn.commit()

    def recent_launches(self, limit: int = 10) -> List[ApplicationRecord]:
        cur = self._conn.execute(
            """SELECT a.* FROM applications a
               WHERE a.last_launched IS NOT NULL
               ORDER BY a.last_launched DESC LIMIT ?""",
            (limit,),
        )
        return [ApplicationRecord.from_row(tuple(r)) for r in cur.fetchall()]

    def recent_installs(self, limit: int = 10) -> List[ApplicationRecord]:
        cur = self._conn.execute(
            "SELECT * FROM applications ORDER BY installed_at DESC LIMIT ?",
            (limit,),
        )
        return [ApplicationRecord.from_row(tuple(r)) for r in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()

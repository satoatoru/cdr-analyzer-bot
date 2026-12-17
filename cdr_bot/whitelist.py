"""Who may use the bot. Admins always may; everyone else must be added by an admin.

Unlike an "empty list means open to everyone" rule, nobody gets in by default: the reports
contain per-employee performance data.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path


class Whitelist:
    def __init__(self, path: Path, admin_ids: frozenset[int]) -> None:
        self.path = Path(path)
        self.admin_ids = admin_ids
        self._lock = threading.Lock()

    def _load(self) -> dict[str, str]:
        if not self.path.exists():
            return {}
        try:
            return dict(json.loads(self.path.read_text(encoding="utf-8")).get("users", {}))
        except (json.JSONDecodeError, AttributeError):
            return {}

    def _save(self, users: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(
            json.dumps({"users": users}, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(tmp, self.path)

    def is_admin(self, user_id: int) -> bool:
        return user_id in self.admin_ids

    def is_allowed(self, user_id: int) -> bool:
        return self.is_admin(user_id) or str(user_id) in self._load()

    def users(self) -> dict[str, str]:
        return self._load()

    def add(self, user_id: int, name: str) -> None:
        with self._lock:
            users = self._load()
            users[str(user_id)] = name
            self._save(users)

    def remove(self, user_id: int) -> str | None:
        with self._lock:
            users = self._load()
            name = users.pop(str(user_id), None)
            if name is not None:
                self._save(users)
            return name

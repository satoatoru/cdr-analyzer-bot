"""The bot's logic without Telegram: collect files per user, build the report."""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from .config import Settings
from .formats import load_call_file
from .mapping import Mapping, load_mapping
from .metrics import compute_metrics, unknown_ids
from .report import save_report

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class FileSummary:
    filename: str
    format_label: str
    rows: int
    agents: int  # distinct known agents in this file
    calls: int
    seconds: int
    unknown_ids: int


class NoData(Exception):
    """A report was requested before any file was added."""


class CdrService:
    def __init__(
        self,
        settings: Settings,
        mapping_loader: Callable[[Settings], Mapping] = load_mapping,
    ) -> None:
        self.settings = settings
        self._mapping_loader = mapping_loader
        self._lock = threading.Lock()
        self._files: dict[int, list[pd.DataFrame]] = {}
        self.mapping = Mapping()
        settings.work_dir.mkdir(parents=True, exist_ok=True)

    # ---- mapping

    def reload_mapping(self) -> Mapping:
        mapping = self._mapping_loader(self.settings)
        with self._lock:
            self.mapping = mapping
        return mapping

    # ---- files

    def add_file(self, user_id: int, path: Path, filename: str) -> FileSummary:
        fmt, frame = load_call_file(path)
        with self._lock:
            self._files.setdefault(user_id, []).append(frame)
            mapping = self.mapping

        resolved = mapping.attach(frame)
        known = resolved[resolved["agent"].notna()]
        return FileSummary(
            filename=filename,
            format_label=fmt.label,
            rows=len(frame),
            agents=int(known["agent"].nunique()),
            calls=int(frame["calls"].sum()),
            seconds=int(frame["duration"].sum()),
            unknown_ids=int(resolved.loc[resolved["agent"].isna(), "agent_id"].nunique()),
        )

    def file_count(self, user_id: int) -> int:
        with self._lock:
            return len(self._files.get(user_id, []))

    def record_count(self, user_id: int) -> int:
        with self._lock:
            return sum(len(f) for f in self._files.get(user_id, []))

    def reset(self, user_id: int) -> None:
        with self._lock:
            self._files.pop(user_id, None)

    # ---- results (ids are resolved here, so /reload also fixes files uploaded earlier)

    def _resolved(self, user_id: int) -> pd.DataFrame:
        with self._lock:
            frames = list(self._files.get(user_id, []))
            mapping = self.mapping
        if not frames:
            raise NoData()
        return mapping.attach(pd.concat(frames, ignore_index=True))

    def missing(self, user_id: int) -> pd.DataFrame:
        return unknown_ids(self._resolved(user_id))

    def build_report(self, user_id: int) -> Path:
        resolved = self._resolved(user_id)
        metrics = compute_metrics(resolved, self.settings.norms)
        path = self.settings.work_dir / f"report_{uuid.uuid4().hex}.xlsx"
        with self._lock:
            mapping = self.mapping
        return save_report(metrics, mapping, self.settings.norms, path)

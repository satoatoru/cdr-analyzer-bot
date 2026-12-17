"""Supported export formats and their conversion to one common table.

A format is described by data, not code: which columns identify it and which columns hold the
agent, the duration and so on. To support another PBX, add a CallFormat to FORMATS.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .parsing import extract_extension, parse_duration


class UnsupportedFile(Exception):
    """The file type, or its columns, are not something the bot can read."""


@dataclass(frozen=True)
class CallFormat:
    name: str  # also the column name in the mapping table that holds this system's ids
    label: str
    detect: frozenset[str]  # lower-case columns that must all be present
    agent: str  # column with the agent id (or the agent name if agent_is_name)
    duration: str
    dialed: str | None = None
    calls: str | None = None  # column with a pre-aggregated call count
    unique: str | None = None  # column with a pre-aggregated unique-number count
    calls_per_row: int = 1  # used when there is no calls column
    detail: bool = True  # False for per-agent summaries (no individual calls to inspect)
    agent_is_name: bool = False


FORMATS: tuple[CallFormat, ...] = (
    # Standard Asterisk CDR export: one row per call, the caller's extension is in `src`.
    CallFormat(
        name="asterisk",
        label="Asterisk CDR",
        detect=frozenset({"src", "dst", "billsec"}),
        agent="src",
        duration="billsec",
        dialed="dst",
    ),
    # Hosted PBX export where the caller looks like 'Anna <1001>'.
    CallFormat(
        name="hosted_pbx",
        label="Hosted PBX",
        detect=frozenset({"call from", "call to", "talk duration"}),
        agent="call from",
        duration="talk duration",
        dialed="call to",
    ),
    # A minimal CSV any system can produce.
    CallFormat(
        name="generic_csv",
        label="Generic CSV",
        detect=frozenset({"caller", "callee", "duration"}),
        agent="caller",
        duration="duration",
        dialed="callee",
    ),
    # Already summarised per agent (e.g. a dialer report): totals only.
    CallFormat(
        name="summary",
        label="Agent summary",
        detect=frozenset({"agent", "calls", "talk time"}),
        agent="agent",
        duration="talk time",
        calls="calls",
        unique="unique numbers",
        detail=False,
    ),
    # Talk time that is tracked by hand, e.g. messenger calls: agent name + minutes.
    CallFormat(
        name="minutes",
        label="Manual minutes",
        detect=frozenset({"agent", "minutes"}),
        agent="agent",
        duration="minutes",
        calls_per_row=0,
        detail=False,
        agent_is_name=True,
    ),
)

FORMAT_NAMES = tuple(f.name for f in FORMATS)
COMMON_COLUMNS = ["agent_id", "format", "source", "agent_is_name", "duration", "calls",
                  "dialed", "unique_hint", "detail"]


def read_table(path: Path) -> pd.DataFrame:
    """Read a CSV or XLSX file with lower-cased, trimmed column names."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        frame = pd.read_excel(path, dtype=str)
    elif suffix in (".csv", ".txt", ".tsv"):
        try:
            frame = pd.read_csv(path, dtype=str, encoding="utf-8-sig", sep=None, engine="python")
        except UnicodeDecodeError:
            frame = pd.read_csv(path, dtype=str, encoding="cp1251", sep=None, engine="python")
    else:
        raise UnsupportedFile(f"Тип файла {suffix or '(без расширения)'} не поддерживается: нужен CSV или XLSX.")
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    return frame


def detect_format(columns: list[str]) -> CallFormat:
    present = set(columns)
    matches = [f for f in FORMATS if f.detect <= present]
    if not matches:
        raise UnsupportedFile(
            "Не удалось определить формат файла. Найденные колонки: "
            + ", ".join(columns[:12])
        )
    return max(matches, key=lambda f: len(f.detect))  # the most specific match wins


def normalize(frame: pd.DataFrame, fmt: CallFormat) -> pd.DataFrame:
    """Convert a file in `fmt` to the common table (see COMMON_COLUMNS)."""
    agent = frame[fmt.agent].fillna("").astype(str).str.strip()
    if not fmt.agent_is_name:
        agent = agent.map(extract_extension)

    if fmt.calls and fmt.calls in frame.columns:
        calls = pd.to_numeric(frame[fmt.calls], errors="coerce").fillna(0).astype(int)
    else:
        calls = pd.Series(fmt.calls_per_row, index=frame.index, dtype=int)

    if fmt.dialed and fmt.dialed in frame.columns:
        dialed = frame[fmt.dialed].fillna("").astype(str).str.strip()
    else:
        dialed = pd.Series("", index=frame.index)

    if fmt.unique and fmt.unique in frame.columns:
        unique = pd.to_numeric(frame[fmt.unique], errors="coerce").fillna(0).astype(int)
    else:
        unique = pd.Series(0, index=frame.index, dtype=int)

    # "minutes" is the only format whose duration column is not in seconds.
    unit = 60 if fmt.name == "minutes" else 1
    result = pd.DataFrame(
        {
            "agent_id": agent,
            "format": fmt.name,
            "source": fmt.label,
            "agent_is_name": fmt.agent_is_name,
            "duration": frame[fmt.duration].map(parse_duration) * unit,
            "calls": calls,
            "dialed": dialed,
            "unique_hint": unique,
            "detail": fmt.detail,
        }
    )
    return result[result["agent_id"] != ""].reset_index(drop=True)[COMMON_COLUMNS]


def load_call_file(path: Path) -> tuple[CallFormat, pd.DataFrame]:
    frame = read_table(path)
    fmt = detect_format(list(frame.columns))
    return fmt, normalize(frame, fmt)

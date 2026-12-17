"""Mapping of PBX ids to agents, with their team and group.

The mapping is a table with a header row:

    Agent, Team, Group, asterisk, hosted_pbx, generic_csv, summary

`Team` and `Group` are optional. Every other column is named after a format (see formats.py) and
holds that system's id for the agent; several ids can be separated with ';' or ','.
"""

from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import Settings
from .formats import FORMAT_NAMES

log = logging.getLogger(__name__)


def _id_key(value: str) -> str:
    """Compare ids ignoring case, spaces and leading zeros of numeric ids."""
    text = value.strip().lower()
    return (text.lstrip("0") or "0") if text.isdigit() else text


@dataclass
class Mapping:
    teams: dict[str, str] = field(default_factory=dict)  # agent -> team
    groups: dict[str, str] = field(default_factory=dict)  # agent -> group
    ids: dict[str, dict[str, str]] = field(default_factory=dict)  # format -> id key -> agent
    conflicts: list[str] = field(default_factory=list)  # ids given to several agents
    _names: dict[str, str] = field(default_factory=dict)  # lower-case name -> agent

    @property
    def agents(self) -> list[str]:
        return sorted(self.teams)

    @classmethod
    def from_rows(cls, rows: list[list[str]]) -> "Mapping":
        mapping = cls()
        if not rows:
            return mapping

        header = [str(h).strip().lower() for h in rows[0]]
        if "agent" not in header:
            raise ValueError("В таблице соответствий нужна колонка 'Agent'.")
        position = {name: i for i, name in enumerate(header)}

        def cell(row: list[str], name: str) -> str:
            i = position.get(name)
            return str(row[i]).strip() if i is not None and i < len(row) else ""

        id_columns = [name for name in FORMAT_NAMES if name in position]
        for row in rows[1:]:
            agent = cell(row, "agent")
            if not agent:
                continue
            mapping.teams[agent] = cell(row, "team")
            mapping.groups[agent] = cell(row, "group")
            mapping._names[agent.lower()] = agent

            for fmt_name in id_columns:
                for raw_id in re.split(r"[;,]", cell(row, fmt_name)):
                    if not raw_id.strip():
                        continue
                    table = mapping.ids.setdefault(fmt_name, {})
                    key = _id_key(raw_id)
                    if key in table and table[key] != agent:
                        mapping.conflicts.append(
                            f"{fmt_name}: id {raw_id.strip()} указан у {table[key]} и у {agent}"
                        )
                        continue
                    table[key] = agent
        return mapping

    def resolve(self, fmt_name: str, agent_id: str, agent_is_name: bool = False) -> str | None:
        """The agent for an id (or a name), or None. Matching is exact on purpose:
        a substring match would let id '10' take over calls of '101'."""
        if agent_is_name:
            return self._names.get(agent_id.strip().lower())
        return self.ids.get(fmt_name, {}).get(_id_key(agent_id))

    def attach(self, frame: pd.DataFrame) -> pd.DataFrame:
        """Add an `agent` column to a common table (None where the id is unknown)."""
        result = frame.copy()
        result["agent"] = [
            self.resolve(fmt, agent_id, is_name)
            for fmt, agent_id, is_name in zip(
                result["format"], result["agent_id"], result["agent_is_name"]
            )
        ]
        return result


def load_mapping_csv(path: Path) -> Mapping:
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return Mapping.from_rows(list(csv.reader(handle)))


def load_mapping_sheets(settings: Settings) -> Mapping:
    """Read the same table from a Google Sheet through a service account."""
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds = service_account.Credentials.from_service_account_file(
        settings.service_account_file,
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
    )
    if settings.delegated_user:
        creds = creds.with_subject(settings.delegated_user)
    service = build("sheets", "v4", credentials=creds, cache_discovery=False)
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=settings.spreadsheet_id, range=settings.mapping_range)
        .execute()
    )
    return Mapping.from_rows(result.get("values", []))


def load_mapping(settings: Settings) -> Mapping:
    if settings.mapping_source == "sheets":
        mapping = load_mapping_sheets(settings)
    else:
        mapping = load_mapping_csv(settings.mapping_csv)
    for conflict in mapping.conflicts:
        log.warning("Mapping conflict: %s", conflict)
    return mapping

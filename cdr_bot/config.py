"""Settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Norms:
    calls: int  # expected calls per agent per period
    seconds: int  # expected talk time per agent per period
    quality_threshold: int  # a call longer than this many seconds counts as "quality"


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_ids: frozenset[int]
    whitelist_file: Path
    work_dir: Path
    mapping_source: str  # "csv" or "sheets"
    mapping_csv: Path
    spreadsheet_id: str | None
    mapping_range: str
    service_account_file: str
    delegated_user: str | None
    norms: Norms


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise SystemExit(f"{name} must be a whole number, got {raw!r}.")


def load_settings() -> Settings:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("BOT_TOKEN is not set. Copy .env.example to .env and fill it in.")

    admin_raw = [p.strip() for p in os.environ.get("ADMIN_IDS", "").split(",") if p.strip()]
    try:
        admin_ids = frozenset(int(p) for p in admin_raw)
    except ValueError:
        raise SystemExit("ADMIN_IDS must be a comma-separated list of numeric Telegram ids.")

    source = os.environ.get("MAPPING_SOURCE", "csv").strip().lower()
    if source not in ("csv", "sheets"):
        raise SystemExit("MAPPING_SOURCE must be 'csv' or 'sheets'.")
    spreadsheet_id = os.environ.get("SPREADSHEET_ID", "").strip() or None
    if source == "sheets" and not spreadsheet_id:
        raise SystemExit("SPREADSHEET_ID is required when MAPPING_SOURCE=sheets.")

    return Settings(
        bot_token=token,
        admin_ids=admin_ids,
        whitelist_file=Path(os.environ.get("WHITELIST_FILE", "data/whitelist.json")),
        work_dir=Path(os.environ.get("WORK_DIR") or Path(tempfile.gettempdir()) / "cdr_bot"),
        mapping_source=source,
        mapping_csv=Path(os.environ.get("MAPPING_CSV", "data/mapping.csv")),
        spreadsheet_id=spreadsheet_id,
        mapping_range=os.environ.get("MAPPING_RANGE", "Mapping!A:Z"),
        service_account_file=os.environ.get(
            "GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/service_account.json"
        ),
        delegated_user=os.environ.get("GOOGLE_DELEGATED_USER") or None,
        norms=Norms(
            calls=_int("NORM_CALLS", 100),
            seconds=_int("NORM_SECONDS", 3600),
            quality_threshold=_int("QUALITY_THRESHOLD_SECONDS", 120),
        ),
    )

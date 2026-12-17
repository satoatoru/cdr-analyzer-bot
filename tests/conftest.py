import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest

from cdr_bot.config import Norms, Settings


@pytest.fixture
def sample_dir():
    return ROOT / "sample_data"


@pytest.fixture
def norms():
    return Norms(calls=100, seconds=3600, quality_threshold=120)


@pytest.fixture
def settings(tmp_path, norms, sample_dir):
    return Settings(
        bot_token="test", admin_ids=frozenset({1}), whitelist_file=tmp_path / "wl.json",
        work_dir=tmp_path / "work", mapping_source="csv", mapping_csv=sample_dir / "mapping.csv",
        spreadsheet_id=None, mapping_range="Mapping!A:Z", service_account_file="x",
        delegated_user=None, norms=norms,
    )

import openpyxl
import pytest

from cdr_bot.mapping import Mapping
from cdr_bot.service import CdrService, NoData

FILES = ["asterisk_cdr.csv", "hosted_pbx_cdr.csv", "generic_cdr.csv", "agent_summary.xlsx", "manual_minutes.csv"]


@pytest.fixture
def service(settings):
    s = CdrService(settings)
    s.reload_mapping()
    return s


def load_all(service, sample_dir, user=7):
    return [service.add_file(user, sample_dir / n, n) for n in FILES]


def test_end_to_end_report(service, sample_dir):
    load_all(service, sample_dir)
    wb = openpyxl.load_workbook(service.build_report(7))
    assert set(wb.sheetnames) == {"Sales", "Support"}
    names = {c.value for ws in wb for row in ws.iter_rows(max_col=1) for c in row}
    assert {"Anna Kovalenko", "Petro Bondar", "Sofia Moroz", "Andrii Savchenko"} <= names
    assert "Unknown Person" not in names and "Guest" not in names


def test_agent_with_two_systems_is_combined(service, sample_dir):
    load_all(service, sample_dir)
    wb = openpyxl.load_workbook(service.build_report(7))
    row = next(r for r in wb["Support"].iter_rows(values_only=True) if r[0] == "Andrii Savchenko")
    assert row[1] > 55  # 60 asterisk calls + 55 from the dialer summary


def test_missing_reports_unknown_ids(service, sample_dir):
    load_all(service, sample_dir)
    ids = set(service.missing(7)["agent_id"])
    assert {"1099", "Unknown Person"} <= ids


def test_reload_fixes_files_uploaded_earlier(settings, sample_dir):
    # Regression: ids used to be resolved at upload time, so /reload could not fix them.
    s = CdrService(settings, mapping_loader=lambda _s: Mapping())
    s.reload_mapping()
    s.add_file(7, sample_dir / "asterisk_cdr.csv", "a")
    assert not s.missing(7).empty and "1001" in set(s.missing(7)["agent_id"])
    s._mapping_loader = lambda st: __import__("cdr_bot.mapping", fromlist=["x"]).load_mapping_csv(st.mapping_csv)
    s.reload_mapping()
    assert "1001" not in set(s.missing(7)["agent_id"])


def test_users_are_isolated_and_reset(service, sample_dir):
    service.add_file(1, sample_dir / "asterisk_cdr.csv", "a")
    assert service.file_count(2) == 0
    with pytest.raises(NoData):
        service.build_report(2)
    service.reset(1)
    assert service.file_count(1) == 0


def test_file_summary(service, sample_dir):
    s = service.add_file(1, sample_dir / "asterisk_cdr.csv", "a.csv")
    assert s.format_label == "Asterisk CDR" and s.unknown_ids == 1 and s.agents == 4

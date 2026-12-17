import pandas as pd
import pytest

from cdr_bot.mapping import Mapping
from cdr_bot.report import build_workbook, status_for


@pytest.mark.parametrize("pct,status", [(0, "red"), (49.9, "red"), (50, "yellow"), (74.9, "yellow"), (75, "green"), (200, "green")])
def test_status_thresholds(pct, status):
    assert status_for(pct) == status


def metrics(rows):
    return pd.DataFrame(rows, columns=["agent", "total_calls", "total_seconds", "unique_numbers",
                                       "quality_calls", "quality_seconds", "pct_calls", "pct_duration", "pct_norm"])


def test_sheet_per_team_and_colours(norms):
    m = Mapping.from_rows([["Agent", "Team", "Group"], ["A", "Sales", "N"], ["B", "Support", "N"], ["C", "", ""]])
    wb = build_workbook(metrics([
        ["A", 100, 3600, 50, 20, 2400, 100, 100, 100.0],
        ["B", 10, 300, 8, 1, 130, 10, 8, 9.0],
        ["C", 80, 2700, 40, 10, 1500, 80, 75, 77.5],
    ]), m, norms)
    assert set(wb.sheetnames) == {"Sales", "Support", "Без команды"}
    ws = wb["Support"]
    rows = {r[0].value: r for r in ws.iter_rows() if r[0].value in ("B",)}
    assert rows["B"][6].value == "9.0%"
    assert rows["B"][6].fill.start_color.rgb.endswith("F8D7DA")  # red


def test_empty_report(norms):
    wb = build_workbook(metrics([]), Mapping(), norms)
    assert wb.worksheets[0]["A1"].value == "Нет данных для отчёта"


def test_sheet_names_are_safe_and_unique(norms):
    m = Mapping.from_rows([["Agent", "Team"], ["A", "R/D: [x]"], ["B", "R-D: -x-"]])
    wb = build_workbook(metrics([["A", 1, 1, 1, 0, 0, 1, 1, 1.0], ["B", 1, 1, 1, 0, 0, 1, 1, 1.0]]), m, norms)
    assert len(set(wb.sheetnames)) == 2 and all(len(n) <= 31 for n in wb.sheetnames)

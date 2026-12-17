"""Excel report: one sheet per team, agents grouped by group and coloured by % of the norm."""

from __future__ import annotations

import re
from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .config import Norms
from .mapping import Mapping
from .parsing import format_duration

NO_TEAM = "Без команды"
NO_GROUP = "Без группы"
RED_BELOW, YELLOW_BELOW = 50, 75  # % of norm

# (fill, font) pairs handed out to groups in alphabetical order.
GROUP_PALETTE = [
    ("EDAFB8", "8B3A4A"), ("F7E1D7", "A0523C"), ("DEDBD2", "6B6558"),
    ("B0C4B1", "3A5A3D"), ("F4C7AB", "8B4513"), ("D6E4F0", "2F5575"),
]
STATUS_STYLES = {
    "red": ("F8D7DA", "A61B29"),
    "yellow": ("FFF3CD", "856404"),
    "green": ("D4EDDA", "155724"),
}

_SIDE = Side(style="thin", color="808080")
BORDER = Border(left=_SIDE, right=_SIDE, top=_SIDE, bottom=_SIDE)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center")


def _fill(color: str) -> PatternFill:
    return PatternFill(start_color=color, end_color=color, fill_type="solid")


def _font(color: str, size: int = 10, bold: bool = True) -> Font:
    return Font(name="Calibri", size=size, bold=bold, color=color)


def status_for(pct_norm: float) -> str:
    if pct_norm < RED_BELOW:
        return "red"
    if pct_norm < YELLOW_BELOW:
        return "yellow"
    return "green"


def _sheet_title(team: str, used: set[str]) -> str:
    title = re.sub(r"[\[\]:*?/\\]", "-", team)[:31] or "Report"
    candidate, n = title, 2
    while candidate in used:
        candidate = f"{title[:28]}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def build_workbook(metrics: pd.DataFrame, mapping: Mapping, norms: Norms) -> openpyxl.Workbook:
    columns = [
        "Агент", "Всего звонков", f"Качественные (>{norms.quality_threshold}с)",
        "Время качественных", "Уникальные номера", "Время разговоров (общее)", "% нормы",
    ]
    widths = [25, 14, 18, 22, 18, 24, 12]

    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    used_titles: set[str] = set()

    if metrics.empty:
        sheet = workbook.create_sheet(_sheet_title("Report", used_titles))
        sheet["A1"] = "Нет данных для отчёта"
        return workbook

    data = metrics.copy()
    data["team"] = data["agent"].map(lambda a: mapping.teams.get(a) or NO_TEAM)
    data["group"] = data["agent"].map(lambda a: mapping.groups.get(a) or NO_GROUP)
    palette = {
        group: GROUP_PALETTE[i % len(GROUP_PALETTE)]
        for i, group in enumerate(sorted(data["group"].unique()))
    }

    for team, team_rows in sorted(data.groupby("team"), key=lambda item: item[0]):
        ws = workbook.create_sheet(_sheet_title(team, used_titles))
        row = 1

        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(columns))
        title = ws.cell(row=row, column=1, value=str(team))
        title.font, title.alignment = _font("37474F", 14), CENTER
        for col in range(1, len(columns) + 1):
            ws.cell(row=row, column=col).fill = _fill("ECEFF1")
            ws.cell(row=row, column=col).border = BORDER
        row += 1

        for group, group_rows in team_rows.sort_values(["group", "pct_norm"], ascending=[True, False]).groupby("group", sort=True):
            fill_color, font_color = palette[group]

            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=len(columns))
            ws.cell(row=row, column=1, value=str(group)).font = _font(font_color, 12)
            ws.cell(row=row, column=1).alignment = CENTER
            for col in range(1, len(columns) + 1):
                ws.cell(row=row, column=col).fill = _fill(fill_color)
                ws.cell(row=row, column=col).border = BORDER
            row += 1

            for col, name in enumerate(columns, 1):
                cell = ws.cell(row=row, column=col, value=name)
                cell.font, cell.fill, cell.alignment, cell.border = (
                    _font(font_color), _fill(fill_color), CENTER, BORDER)
            row += 1

            for _, agent in group_rows.iterrows():
                metric_fill, metric_font = STATUS_STYLES[status_for(agent["pct_norm"])]
                values = [
                    agent["agent"], int(agent["total_calls"]), int(agent["quality_calls"]),
                    format_duration(agent["quality_seconds"]), int(agent["unique_numbers"]),
                    format_duration(agent["total_seconds"]), f"{agent['pct_norm']}%",
                ]
                for col, value in enumerate(values, 1):
                    cell = ws.cell(row=row, column=col, value=value)
                    cell.border = BORDER
                    if col == 1:
                        cell.fill, cell.font, cell.alignment = _fill(fill_color), _font(font_color), LEFT
                    else:
                        cell.fill, cell.font, cell.alignment = (
                            _fill(metric_fill), _font(metric_font), CENTER)
                row += 1

        for col, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(col)].width = width
        ws.freeze_panes = "A2"

    return workbook


def save_report(metrics: pd.DataFrame, mapping: Mapping, norms: Norms, path: Path) -> Path:
    build_workbook(metrics, mapping, norms).save(path)
    return path

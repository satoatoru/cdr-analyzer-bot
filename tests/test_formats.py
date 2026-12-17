import pandas as pd
import pytest

from cdr_bot.formats import UnsupportedFile, detect_format, load_call_file, read_table


def test_detects_every_sample(sample_dir):
    expected = {
        "asterisk_cdr.csv": "asterisk", "hosted_pbx_cdr.csv": "hosted_pbx",
        "generic_cdr.csv": "generic_csv", "agent_summary.xlsx": "summary",
        "manual_minutes.csv": "minutes",
    }
    for name, fmt in expected.items():
        assert load_call_file(sample_dir / name)[0].name == fmt, name


def test_hosted_pbx_extracts_extension(sample_dir):
    _, frame = load_call_file(sample_dir / "hosted_pbx_cdr.csv")
    assert set(frame["agent_id"]) == {"2001", "2002"}


def test_minutes_are_converted_to_seconds(sample_dir):
    _, frame = load_call_file(sample_dir / "manual_minutes.csv")
    row = frame[frame["agent_id"] == "Sofia Moroz"].iloc[0]
    assert row["duration"] == 2400
    assert row["calls"] == 0 and not row["detail"] and row["agent_is_name"]


def test_summary_keeps_reported_counts(sample_dir):
    _, frame = load_call_file(sample_dir / "agent_summary.xlsx")
    row = frame[frame["agent_id"] == "AG-01"].iloc[0]
    assert (row["calls"], row["duration"], row["unique_hint"]) == (110, 3920, 97)


def test_unknown_columns_rejected():
    with pytest.raises(UnsupportedFile):
        detect_format(["foo", "bar"])


def test_unsupported_extension(tmp_path):
    p = tmp_path / "x.pdf"
    p.write_text("x")
    with pytest.raises(UnsupportedFile):
        read_table(p)


def test_columns_are_case_insensitive(tmp_path):
    p = tmp_path / "x.csv"
    pd.DataFrame({"SRC": ["1"], "DST": ["2"], "BillSec": ["10"]}).to_csv(p, index=False)
    assert load_call_file(p)[0].name == "asterisk"

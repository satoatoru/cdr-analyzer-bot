import pytest

from cdr_bot.mapping import Mapping, load_mapping_csv

ROWS = [
    ["Agent", "Team", "Group", "asterisk", "hosted_pbx"],
    ["Anna", "Sales", "North", "101", ""],
    ["Bob", "Sales", "South", "0102; 103", "2001"],
    ["", "x", "y", "999", ""],
]


def test_exact_matching_not_substring():
    m = Mapping.from_rows(ROWS)
    assert m.resolve("asterisk", "101") == "Anna"
    assert m.resolve("asterisk", "10") is None  # '10' must not match '101'
    assert m.resolve("asterisk", "1010") is None


def test_multiple_ids_and_leading_zeros():
    m = Mapping.from_rows(ROWS)
    assert m.resolve("asterisk", "102") == "Bob"
    assert m.resolve("asterisk", "0103") == "Bob"


def test_ids_are_per_format():
    m = Mapping.from_rows(ROWS)
    assert m.resolve("hosted_pbx", "2001") == "Bob"
    assert m.resolve("asterisk", "2001") is None


def test_conflicts_recorded_first_owner_kept():
    rows = ROWS[:2] + [["Cat", "Sales", "North", "101", ""]]
    m = Mapping.from_rows(rows)
    assert m.resolve("asterisk", "101") == "Anna"
    assert len(m.conflicts) == 1


def test_names_case_insensitive():
    assert Mapping.from_rows(ROWS).resolve("minutes", "  ANNA ", agent_is_name=True) == "Anna"


def test_rows_without_agent_skipped_and_header_required():
    assert Mapping.from_rows(ROWS).agents == ["Anna", "Bob"]
    with pytest.raises(ValueError):
        Mapping.from_rows([["Name", "Team"], ["a", "b"]])


def test_loads_sample_csv(sample_dir):
    m = load_mapping_csv(sample_dir / "mapping.csv")
    assert len(m.agents) == 8 and not m.conflicts

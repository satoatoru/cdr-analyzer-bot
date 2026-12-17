import pytest

from cdr_bot.parsing import extract_extension, format_duration, parse_duration


@pytest.mark.parametrize("raw,expected", [
    ('"Anna" <1001>', "1001"), ("Anna [1001]", "1001"), ("PJSIP/1001-0000002a", "1001"),
    ("SIP/1002-0001", "1002"), ("1003", "1003"), ("  1004 ", "1004"), ("", ""), (None, ""),
])
def test_extract_extension(raw, expected):
    assert extract_extension(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("205", 205), ("205.7", 205), ("3:25", 205), ("00:03:25", 205), ("01:00:00", 3600),
    ("", 0), (None, 0), ("nan", 0), ("abc", 0), ("-5", 0), ("1,5", 1),
])
def test_parse_duration(raw, expected):
    assert parse_duration(raw) == expected


def test_format_duration():
    assert format_duration(5) == "5с"
    assert format_duration(125) == "2м 5с"
    assert format_duration(3661) == "1ч 1м 1с"

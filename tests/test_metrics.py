import pandas as pd

from cdr_bot.config import Norms
from cdr_bot.metrics import compute_metrics, unknown_ids


def frame(rows):
    cols = ["agent", "agent_id", "format", "source", "duration", "calls", "dialed", "unique_hint", "detail"]
    df = pd.DataFrame(rows, columns=cols)
    df["agent_is_name"] = False
    return df


NORMS = Norms(calls=10, seconds=1000, quality_threshold=120)


def test_basic_metrics():
    df = frame([
        ["A", "1", "f", "F", 200, 1, "n1", 0, True],
        ["A", "1", "f", "F", 50, 1, "n1", 0, True],
        ["A", "1", "f", "F", 130, 1, "n2", 0, True],
    ])
    r = compute_metrics(df, NORMS).iloc[0]
    assert (r.total_calls, r.total_seconds, r.quality_calls, r.quality_seconds, r.unique_numbers) == (3, 380, 2, 330, 2)
    assert (r.pct_calls, r.pct_duration, r.pct_norm) == (30.0, 38.0, 34.0)


def test_threshold_is_exclusive():
    df = frame([["A", "1", "f", "F", 120, 1, "n", 0, True]])
    assert compute_metrics(df, NORMS).iloc[0].quality_calls == 0


def test_summary_rows_count_toward_totals_not_quality():
    df = frame([
        ["A", "1", "d", "D", 500, 1, "n", 0, True],
        ["A", "AG", "s", "S", 3000, 40, "", 35, False],
    ])
    r = compute_metrics(df, NORMS).iloc[0]
    assert r.total_calls == 41 and r.total_seconds == 3500
    assert r.quality_calls == 1 and r.quality_seconds == 500
    assert r.unique_numbers == 36  # 1 dialed + 35 reported


def test_unknown_agents_dropped_and_listed():
    df = frame([
        ["A", "1", "f", "F", 10, 1, "n", 0, True],
        [None, "9", "f", "F", 99, 1, "n", 0, True],
    ])
    assert list(compute_metrics(df, NORMS)["agent"]) == ["A"]
    u = unknown_ids(df)
    assert list(u["agent_id"]) == ["9"] and u.iloc[0]["seconds"] == 99


def test_empty():
    assert compute_metrics(frame([]), NORMS).empty

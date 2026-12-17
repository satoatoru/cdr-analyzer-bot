"""Per-agent metrics from the common call table. Pure pandas, no I/O."""

from __future__ import annotations

import pandas as pd

from .config import Norms

METRIC_COLUMNS = [
    "agent", "total_calls", "total_seconds", "unique_numbers", "quality_calls",
    "quality_seconds", "pct_calls", "pct_duration", "pct_norm",
]


def compute_metrics(frame: pd.DataFrame, norms: Norms) -> pd.DataFrame:
    """One row per agent.

    - total_calls / total_seconds: everything the agent did, from every source.
    - quality_*: calls longer than the threshold. Only sources with individual calls
      (detail=True) can contribute; per-agent summaries have no single calls to inspect.
    - unique_numbers: distinct dialed numbers, plus unique counts a source reported itself.
    - pct_norm: the average of "% of calls norm" and "% of talk-time norm".

    `frame` must already have an `agent` column (see Mapping.attach); unknown agents are dropped.
    """
    frame = frame[frame["agent"].notna()]
    if frame.empty:
        return pd.DataFrame(columns=METRIC_COLUMNS)

    totals = frame.groupby("agent").agg(
        total_calls=("calls", "sum"), total_seconds=("duration", "sum")
    )

    detail = frame[frame["detail"]]
    dialed = detail[detail["dialed"] != ""].groupby("agent")["dialed"].nunique()
    reported = frame.groupby("agent")["unique_hint"].sum()
    quality = detail[detail["duration"] > norms.quality_threshold].groupby("agent").agg(
        quality_calls=("duration", "size"), quality_seconds=("duration", "sum")
    )

    result = totals.join(quality).fillna(0)
    result["unique_numbers"] = dialed.reindex(result.index).fillna(0) + reported.reindex(
        result.index
    ).fillna(0)
    for column in ("quality_calls", "quality_seconds", "unique_numbers"):
        result[column] = result[column].astype(int)

    result["pct_calls"] = (result["total_calls"] / norms.calls * 100).round(1)
    result["pct_duration"] = (result["total_seconds"] / norms.seconds * 100).round(1)
    result["pct_norm"] = ((result["pct_calls"] + result["pct_duration"]) / 2).round(1)
    return result.reset_index()[METRIC_COLUMNS]


def unknown_ids(frame: pd.DataFrame) -> pd.DataFrame:
    """Ids that are not in the mapping, with how much activity they carry."""
    unknown = frame[frame["agent"].isna()]
    if unknown.empty:
        return pd.DataFrame(columns=["source", "agent_id", "calls", "seconds"])
    summary = (
        unknown.groupby(["source", "agent_id"])
        .agg(calls=("calls", "sum"), seconds=("duration", "sum"))
        .reset_index()
    )
    return summary.sort_values("seconds", ascending=False).reset_index(drop=True)

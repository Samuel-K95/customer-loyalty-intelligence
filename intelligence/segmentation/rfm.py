"""RFM segmentation and own-rhythm lapse flags (point-in-time)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from intelligence import config
from intelligence.data.kpis import build_visits


def _assert_point_in_time(df: pd.DataFrame, as_of_day: int, day_col: str = "day") -> None:
    if df.empty:
        return
    if (df[day_col] > as_of_day).any():
        raise AssertionError(
            f"Point-in-time violation: found {day_col} > as_of_day={as_of_day}"
        )


def visits_as_of(sales: pd.DataFrame, as_of_day: int) -> pd.DataFrame:
    """Visits using only rows with day <= as_of_day."""
    hist = sales[sales["day"] <= as_of_day]
    _assert_point_in_time(hist, as_of_day)
    return build_visits(hist)


def rfm_table(sales: pd.DataFrame, as_of_day: int) -> pd.DataFrame:
    """RFM metrics as of a given day. No demographic fields."""
    visits = visits_as_of(sales, as_of_day)
    if visits.empty:
        return pd.DataFrame(
            columns=[
                "household_key",
                "recency_days",
                "frequency",
                "monetary",
                "r_score",
                "f_score",
                "m_score",
                "rfm_sum",
                "segment",
                "small_segment_flag",
            ]
        )

    agg = visits.groupby("household_key").agg(
        last_day=("day", "max"),
        frequency=("basket_id", "nunique"),
        monetary=("basket_value", "sum"),
    )
    agg["recency_days"] = as_of_day - agg["last_day"]
    agg = agg.reset_index()

    nq = min(config.RFM_N_QUANTILES, max(2, agg["household_key"].nunique()))
    agg["r_score"] = _quintile_score(agg["recency_days"], higher_is_better=False, nq=nq)
    agg["f_score"] = _quintile_score(agg["frequency"], higher_is_better=True, nq=nq)
    agg["m_score"] = _quintile_score(agg["monetary"], higher_is_better=True, nq=nq)
    agg["rfm_sum"] = agg["r_score"] + agg["f_score"] + agg["m_score"]
    agg["segment"] = agg.apply(_name_segment, axis=1)

    counts = agg["segment"].value_counts()
    small = set(counts[counts < config.RFM_SMALL_SEGMENT_N].index)
    agg["small_segment_flag"] = agg["segment"].isin(small)
    return agg[
        [
            "household_key",
            "recency_days",
            "frequency",
            "monetary",
            "r_score",
            "f_score",
            "m_score",
            "rfm_sum",
            "segment",
            "small_segment_flag",
        ]
    ]


def _quintile_score(series: pd.Series, higher_is_better: bool, nq: int) -> pd.Series:
    if higher_is_better:
        ranked = series.rank(method="first", ascending=True)
    else:
        ranked = series.rank(method="first", ascending=False)
    try:
        return pd.qcut(ranked, nq, labels=False, duplicates="drop") + 1
    except ValueError:
        return pd.Series(np.ones(len(series), dtype=int), index=series.index)


def _name_segment(row: pd.Series) -> str:
    r, f, m, s = row["r_score"], row["f_score"], row["m_score"], row["rfm_sum"]
    if s >= 13 and r >= 4 and f >= 4:
        return "Champions"
    if s >= 10 and f >= 3:
        return "Loyal"
    if r <= 2 and f >= 3:
        return "At risk"
    if r <= 2 and f <= 2:
        return "Lapsed"
    if f <= 2 and r >= 4:
        return "New"
    if s >= 8:
        return "Loyal"
    if r <= 2:
        return "At risk"
    return "New"


def segment_summary(rfm: pd.DataFrame) -> pd.DataFrame:
    if rfm.empty:
        return pd.DataFrame()
    g = (
        rfm.groupby("segment")
        .agg(
            n_households=("household_key", "nunique"),
            avg_recency=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
            small_flag=("small_segment_flag", "max"),
        )
        .reset_index()
        .sort_values("n_households", ascending=False)
    )
    return g


def lapse_flags(
    sales: pd.DataFrame,
    as_of_day: int,
    k: float = config.LAPSE_MEDIAN_GAP_MULT,
    min_visits: int = config.MIN_VISITS_FOR_LAPSE,
) -> pd.DataFrame:
    """Flag households whose gap since last visit exceeds k × their own median gap.

    Churn is never observed in grocery — this is a rhythm-relative lapse flag only.
    """
    visits = visits_as_of(sales, as_of_day)
    if visits.empty:
        return pd.DataFrame(
            columns=[
                "household_key",
                "last_visit_day",
                "days_since_last",
                "median_gap",
                "threshold",
                "n_visits",
                "lapsed",
            ]
        )

    records = []
    for hh, grp in visits.groupby("household_key"):
        days = np.sort(grp["day"].unique())
        n_visits = len(days)
        last = int(days[-1])
        days_since = as_of_day - last
        if n_visits < min_visits:
            median_gap = np.nan
            threshold = np.nan
            lapsed = False
        else:
            gaps = np.diff(days)
            median_gap = float(np.median(gaps)) if len(gaps) else np.nan
            threshold = k * median_gap if np.isfinite(median_gap) else np.nan
            lapsed = bool(np.isfinite(threshold) and days_since > threshold)
        records.append(
            {
                "household_key": hh,
                "last_visit_day": last,
                "days_since_last": days_since,
                "median_gap": median_gap,
                "threshold": threshold,
                "n_visits": n_visits,
                "lapsed": lapsed,
            }
        )
    out = pd.DataFrame(records)
    _assert_point_in_time(
        visits.rename(columns={"day": "day"}), as_of_day
    )
    return out.sort_values(["lapsed", "days_since_last"], ascending=[False, False])

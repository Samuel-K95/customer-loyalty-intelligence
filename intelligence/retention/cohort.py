"""Cohort retention by first-purchase period."""

from __future__ import annotations

import numpy as np
import pandas as pd

from intelligence.data.kpis import build_visits


def _period(day: int, period_days: int = 30) -> int:
    return int(day) // period_days


def cohort_retention(
    sales: pd.DataFrame,
    period_days: int = 30,
    max_periods: int = 6,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly-ish activity retention by first-purchase cohort.

    Retention definition: customer made >=1 purchase in that period index.
    This is grocery activity retention, not subscription retention.
    """
    visits = build_visits(sales)
    id_col = "household_key"
    if "customer_id" in sales.columns:
        # rebuild with customer_id if present on sales
        visits = (
            sales.groupby(["customer_id", "basket_id"], as_index=False)
            .agg(day=("day", "min"), basket_value=("sales_value", "sum"))
        )
        id_col = "customer_id"

    first = visits.groupby(id_col)["day"].min().rename("first_day")
    v = visits.join(first, on=id_col)
    v["cohort"] = v["first_day"].map(lambda d: _period(d, period_days))
    v["period"] = v["day"].map(lambda d: _period(d, period_days))
    v["period_offset"] = v["period"] - v["cohort"]

    cohort_sizes = (
        v.groupby("cohort")[id_col].nunique().rename("cohort_size").reset_index()
    )

    active = (
        v[v["period_offset"].between(0, max_periods)]
        .groupby(["cohort", "period_offset"])[id_col]
        .nunique()
        .rename("active")
        .reset_index()
    )
    table = active.merge(cohort_sizes, on="cohort")
    table["retention"] = table["active"] / table["cohort_size"]

    heatmap = table.pivot(index="cohort", columns="period_offset", values="retention")
    return table, heatmap


def cohort_revenue(sales: pd.DataFrame, period_days: int = 30) -> pd.DataFrame:
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    first = sales.groupby(id_col)["day"].min().rename("first_day")
    s = sales.join(first, on=id_col)
    s["cohort"] = s["first_day"].map(lambda d: _period(d, period_days))
    s["period"] = s["day"].map(lambda d: _period(d, period_days))
    s["period_offset"] = s["period"] - s["cohort"]
    rev = (
        s.groupby(["cohort", "period_offset"])["sales_value"]
        .sum()
        .rename("revenue")
        .reset_index()
    )
    return rev

"""Baseline and weekly KPIs for Stages 01 and 03.

Definitions
-----------
visit          = unique (household_key, basket_id)
basket_value   = sum(sales_value) per basket_id
weekly_sales   = sum(sales_value) in the week
weekly_visits  = count of visits in the week
avg_basket     = weekly_sales / weekly_visits
visits_per_active_hh = weekly_visits / active households that week
active_hh_rate = active households / all households observed to date
department_mix = department sales / weekly sales
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from intelligence import config


def build_visits(sales: pd.DataFrame) -> pd.DataFrame:
    """One row per visit = unique (household_key, basket_id)."""
    g = (
        sales.groupby(["household_key", "basket_id"], as_index=False)
        .agg(
            day=("day", "min"),
            week_no=("week_no", "min"),
            basket_value=("sales_value", "sum"),
            n_lines=("sales_value", "size"),
            store_id=("store_id", "first"),
        )
        .sort_values(["household_key", "day", "basket_id"])
        .reset_index(drop=True)
    )
    return g


def weekly_kpis(sales: pd.DataFrame, visits: pd.DataFrame | None = None) -> pd.DataFrame:
    """Compute weekly store-level KPIs."""
    if visits is None:
        visits = build_visits(sales)

    all_hh = set(sales["household_key"].unique())
    weeks = sorted(sales["week_no"].dropna().unique())
    rows = []
    seen_hh: set = set()

    for w in weeks:
        v_w = visits[visits["week_no"] == w]
        s_w = sales[sales["week_no"] == w]
        active = set(v_w["household_key"].unique())
        seen_hh |= active
        weekly_sales = float(s_w["sales_value"].sum())
        weekly_visits = int(len(v_w))
        avg_basket = weekly_sales / weekly_visits if weekly_visits else np.nan
        visits_per_active = weekly_visits / len(active) if active else np.nan
        active_rate = len(active) / len(all_hh) if all_hh else np.nan
        rows.append(
            {
                "week_no": int(w),
                "weekly_sales": weekly_sales,
                "weekly_visits": weekly_visits,
                "avg_basket_value": avg_basket,
                "active_households": len(active),
                "visits_per_active_household": visits_per_active,
                "active_household_rate": active_rate,
                "households_seen_to_date": len(seen_hh),
            }
        )
    return pd.DataFrame(rows)


def department_mix(sales: pd.DataFrame, week_no: int | None = None) -> pd.DataFrame:
    df = sales if week_no is None else sales[sales["week_no"] == week_no]
    mix = (
        df.groupby("department", dropna=False)["sales_value"]
        .sum()
        .reset_index(name="sales")
    )
    total = mix["sales"].sum()
    mix["share"] = mix["sales"] / total if total else 0.0
    return mix.sort_values("share", ascending=False).reset_index(drop=True)


def baseline_kpis(
    sales: pd.DataFrame,
    week_start: int = config.BASELINE_WEEK_START,
    week_end: int = config.BASELINE_WEEK_END,
) -> dict:
    """Aggregate KPIs over the pre-launch baseline window."""
    mask = (sales["week_no"] >= week_start) & (sales["week_no"] <= week_end)
    base = sales.loc[mask]
    visits = build_visits(base)
    weekly = weekly_kpis(base, visits)
    mix = department_mix(base)
    return {
        "week_start": week_start,
        "week_end": week_end,
        "total_sales": float(base["sales_value"].sum()),
        "total_visits": int(len(visits)),
        "avg_weekly_sales": float(weekly["weekly_sales"].mean()) if len(weekly) else 0.0,
        "avg_weekly_visits": float(weekly["weekly_visits"].mean()) if len(weekly) else 0.0,
        "avg_basket_value": float(visits["basket_value"].mean()) if len(visits) else 0.0,
        "avg_visits_per_active_household": float(
            weekly["visits_per_active_household"].mean()
        )
        if len(weekly)
        else 0.0,
        "avg_active_household_rate": float(weekly["active_household_rate"].mean())
        if len(weekly)
        else 0.0,
        "n_households": int(base["household_key"].nunique()),
        "department_mix": mix,
        "weekly": weekly,
    }


def week_over_week(
    weekly: pd.DataFrame,
    this_week: int,
    std_window: int = config.WEEKLY_CHANGE_STD_WINDOW,
    std_mult: float = config.WEEKLY_CHANGE_STD_MULT,
) -> pd.DataFrame:
    """This week vs last week with absolute/% change and volatility flags."""
    metrics = [
        "weekly_sales",
        "weekly_visits",
        "avg_basket_value",
        "active_households",
        "visits_per_active_household",
        "active_household_rate",
    ]
    cur = weekly[weekly["week_no"] == this_week]
    prev = weekly[weekly["week_no"] == this_week - 1]
    if cur.empty or prev.empty:
        raise ValueError(f"Need both week {this_week} and {this_week - 1} in weekly KPIs")

    hist = weekly[
        (weekly["week_no"] >= this_week - std_window) & (weekly["week_no"] < this_week)
    ]
    rows = []
    for m in metrics:
        c = float(cur.iloc[0][m])
        p = float(prev.iloc[0][m])
        abs_chg = c - p
        pct_chg = abs_chg / p if p not in (0, 0.0) and not np.isnan(p) else np.nan
        trailing = hist[m].astype(float)
        # flag on WoW absolute change vs trailing WoW change volatility
        if len(hist) >= 3:
            hist_vals = weekly[
                (weekly["week_no"] >= this_week - std_window)
                & (weekly["week_no"] <= this_week)
            ][m].astype(float)
            wow_diffs = hist_vals.diff().dropna()
            thresh = std_mult * float(wow_diffs.std()) if len(wow_diffs) else np.nan
            flagged = bool(np.isfinite(thresh) and abs(abs_chg) > thresh)
        else:
            thresh = np.nan
            flagged = False
        rows.append(
            {
                "metric": m,
                "this_week": c,
                "last_week": p,
                "abs_change": abs_chg,
                "pct_change": pct_chg,
                "flag_threshold": thresh,
                "flagged": flagged,
            }
        )
    return pd.DataFrame(rows)


def visit_funnel(visits: pd.DataFrame, as_of_week: int) -> pd.DataFrame:
    """Share of households with 1st / 2nd / 3rd+ visit by as_of_week."""
    v = visits[visits["week_no"] <= as_of_week].copy()
    v["visit_rank"] = v.groupby("household_key").cumcount() + 1
    hh = v.groupby("household_key")["visit_rank"].max().rename("max_visits")
    n = len(hh)
    rows = []
    for k, label in [(1, "1st_visit"), (2, "2nd_visit"), (3, "3rd_plus_visit")]:
        if k < 3:
            count = int((hh >= k).sum())
        else:
            count = int((hh >= 3).sum())
        rows.append(
            {
                "milestone": label,
                "households": count,
                "share_of_households": count / n if n else 0.0,
            }
        )
    return pd.DataFrame(rows)


def weekly_return_rate(visits: pd.DataFrame) -> pd.DataFrame:
    """Among households active in week w-1, share also active in week w."""
    weeks = sorted(visits["week_no"].unique())
    rows = []
    for i, w in enumerate(weeks):
        if i == 0:
            continue
        prev = set(visits.loc[visits["week_no"] == weeks[i - 1], "household_key"])
        cur = set(visits.loc[visits["week_no"] == w, "household_key"])
        rate = len(prev & cur) / len(prev) if prev else np.nan
        rows.append(
            {
                "week_no": int(w),
                "prev_active": len(prev),
                "returned": len(prev & cur),
                "return_rate": rate,
            }
        )
    return pd.DataFrame(rows)

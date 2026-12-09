"""Data quality scorecard for Stage 01."""

from __future__ import annotations

import pandas as pd


def _flag(status: str) -> str:
    return status  # pass / warn / fail


def build_quality_scorecard(sales: pd.DataFrame) -> pd.DataFrame:
    """Return a tidy scorecard: check, value, detail, status."""
    rows: list[dict] = []
    n = len(sales)

    rows.append(
        {
            "check": "row_count",
            "value": n,
            "detail": "Total sales line rows",
            "status": _flag("pass" if n > 0 else "fail"),
        }
    )

    dup_count = int(sales.duplicated().sum())
    rows.append(
        {
            "check": "duplicate_rows",
            "value": dup_count,
            "detail": f"{dup_count / n:.2%} of rows" if n else "n/a",
            "status": _flag("pass" if dup_count == 0 else ("warn" if dup_count / max(n, 1) < 0.01 else "fail")),
        }
    )

    for col in sales.columns:
        miss = int(sales[col].isna().sum())
        rate = miss / n if n else 0.0
        status = "pass" if rate == 0 else ("warn" if rate < 0.05 else "fail")
        rows.append(
            {
                "check": f"missing_{col}",
                "value": miss,
                "detail": f"{rate:.2%} missing",
                "status": _flag(status),
            }
        )

    if "quantity" in sales.columns:
        bad_qty = int(((sales["quantity"] <= 0) | sales["quantity"].isna()).sum())
        rows.append(
            {
                "check": "nonpositive_quantity",
                "value": bad_qty,
                "detail": "quantity <= 0 or null",
                "status": _flag("pass" if bad_qty == 0 else "warn"),
            }
        )

    if "sales_value" in sales.columns:
        bad_sales = int(((sales["sales_value"] < 0) | sales["sales_value"].isna()).sum())
        zero_sales = int((sales["sales_value"] == 0).sum())
        rows.append(
            {
                "check": "negative_or_null_sales_value",
                "value": bad_sales,
                "detail": "sales_value < 0 or null",
                "status": _flag("pass" if bad_sales == 0 else "fail"),
            }
        )
        rows.append(
            {
                "check": "zero_sales_value",
                "value": zero_sales,
                "detail": "sales_value == 0 (may be free/promo lines)",
                "status": _flag("pass" if zero_sales / max(n, 1) < 0.05 else "warn"),
            }
        )

    day_min = int(sales["day"].min()) if "day" in sales.columns and n else None
    day_max = int(sales["day"].max()) if "day" in sales.columns and n else None
    week_min = int(sales["week_no"].min()) if "week_no" in sales.columns and n else None
    week_max = int(sales["week_no"].max()) if "week_no" in sales.columns and n else None
    rows.append(
        {
            "check": "date_range_days",
            "value": f"{day_min}–{day_max}" if day_min is not None else "n/a",
            "detail": f"weeks {week_min}–{week_max}" if week_min is not None else "n/a",
            "status": _flag("pass" if day_min is not None else "fail"),
        }
    )

    if day_min is not None and day_max is not None:
        observed_days = set(sales["day"].dropna().astype(int).unique())
        expected = set(range(day_min, day_max + 1))
        missing_days = sorted(expected - observed_days)
        rows.append(
            {
                "check": "days_with_no_transactions",
                "value": len(missing_days),
                "detail": (
                    f"examples: {missing_days[:10]}"
                    if missing_days
                    else "all days in range have activity"
                ),
                "status": _flag("pass" if len(missing_days) == 0 else "warn"),
            }
        )

    if {"household_key", "basket_id"}.issubset(sales.columns):
        visits = sales.groupby("household_key")["basket_id"].nunique()
        single_visit = int((visits == 1).sum())
        rows.append(
            {
                "check": "households_with_single_visit",
                "value": single_visit,
                "detail": f"{single_visit / max(len(visits), 1):.1%} of households",
                "status": _flag("warn" if single_visit / max(len(visits), 1) > 0.4 else "pass"),
            }
        )

    if "department" in sales.columns:
        unknown_dept = int(sales["department"].isna().sum() + (sales["department"] == "nan").sum())
        rows.append(
            {
                "check": "unknown_department",
                "value": unknown_dept,
                "detail": "lines without a department after product join",
                "status": _flag("pass" if unknown_dept / max(n, 1) < 0.01 else "warn"),
            }
        )

    return pd.DataFrame(rows)

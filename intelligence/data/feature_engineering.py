"""Shared point-in-time customer feature layer (vectorized)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from intelligence import config
from intelligence.data.kpis import build_visits


WINDOWS = (7, 30, 90, 180)


def _assert_pit(sales: pd.DataFrame, as_of_day: int) -> pd.DataFrame:
    hist = sales[sales["day"] <= as_of_day].copy()
    if not hist.empty and (hist["day"] > as_of_day).any():
        raise AssertionError("point-in-time violation")
    return hist


def build_customer_features(
    sales: pd.DataFrame,
    as_of_day: int,
    tenant_id: str = config.TENANT_ID,
) -> pd.DataFrame:
    hist = _assert_pit(sales, as_of_day)
    if hist.empty:
        return pd.DataFrame()

    if "customer_id" not in hist.columns:
        hist = hist.copy()
        hist["customer_id"] = hist["household_key"]

    visits = (
        hist.groupby(["customer_id", "basket_id"], as_index=False)
        .agg(day=("day", "min"), week_no=("week_no", "min"), basket_value=("sales_value", "sum"))
        .sort_values(["customer_id", "day"])
    )

    agg = visits.groupby("customer_id").agg(
        first_purchase_day=("day", "min"),
        last_purchase_day=("day", "max"),
        frequency_lifetime=("basket_id", "nunique"),
        monetary_lifetime=("basket_value", "sum"),
        avg_basket_value=("basket_value", "mean"),
        median_basket_value=("basket_value", "median"),
        acquisition_cohort_week=("week_no", "min"),
    )
    agg["recency_days"] = as_of_day - agg["last_purchase_day"]
    agg["tenure_days"] = agg["last_purchase_day"] - agg["first_purchase_day"]

    # interpurchase gaps
    visits["prev_day"] = visits.groupby("customer_id")["day"].shift(1)
    visits["gap"] = visits["day"] - visits["prev_day"]
    gaps = visits.dropna(subset=["gap"]).groupby("customer_id")["gap"].agg(
        avg_days_between_purchases="mean",
        std_days_between_purchases="std",
    )
    agg = agg.join(gaps, how="left")

    # product / category diversity
    if "department" in hist.columns:
        div = hist.groupby("customer_id").agg(
            n_unique_products=("product_id", "nunique"),
            n_unique_categories=("department", "nunique"),
        )
    else:
        div = hist.groupby("customer_id").agg(n_unique_products=("product_id", "nunique"))
        div["n_unique_categories"] = 0
    agg = agg.join(div, how="left")

    for w in WINDOWS:
        start = as_of_day - w
        wvisits = visits[(visits["day"] > start) & (visits["day"] <= as_of_day)]
        cnt = wvisits.groupby("customer_id").size().rename(f"purchases_last_{w}d")
        sp = wvisits.groupby("customer_id")["basket_value"].sum().rename(f"spend_last_{w}d")
        agg = agg.join(cnt, how="left").join(sp, how="left")
        agg[f"purchases_last_{w}d"] = agg[f"purchases_last_{w}d"].fillna(0).astype(int)
        agg[f"spend_last_{w}d"] = agg[f"spend_last_{w}d"].fillna(0.0)

    # trends
    recent = agg["spend_last_30d"]
    prior_visits = visits[(visits["day"] > as_of_day - 60) & (visits["day"] <= as_of_day - 30)]
    prior_spend = prior_visits.groupby("customer_id")["basket_value"].sum().rename("prior_spend")
    prior_n = prior_visits.groupby("customer_id").size().rename("prior_n")
    agg = agg.join(prior_spend, how="left").join(prior_n, how="left")
    agg["spend_trend_30d"] = recent - agg["prior_spend"].fillna(0)
    agg["visit_trend_30d"] = agg["purchases_last_30d"] - agg["prior_n"].fillna(0)
    agg = agg.drop(columns=["prior_spend", "prior_n"], errors="ignore")

    out = agg.reset_index()
    out.insert(0, "tenant_id", tenant_id)
    out.insert(2, "as_of_day", as_of_day)
    return out


def persist_features(features: pd.DataFrame, path: Path | None = None) -> Path:
    config.DATA_FEATURES.mkdir(parents=True, exist_ok=True)
    path = path or (config.DATA_FEATURES / "customer_features.parquet")
    features.to_parquet(path, index=False)
    features.to_csv(path.with_suffix(".csv"), index=False)
    return path


def feature_quality_checks(features: pd.DataFrame) -> pd.DataFrame:
    rows = []
    n = len(features)
    rows.append({"check": "row_count", "value": n, "status": "pass" if n > 0 else "fail"})
    if n == 0:
        return pd.DataFrame(rows)
    dup = int(features.duplicated(["tenant_id", "customer_id", "as_of_day"]).sum())
    rows.append({"check": "duplicate_keys", "value": dup, "status": "pass" if dup == 0 else "fail"})
    for col in ("recency_days", "frequency_lifetime", "monetary_lifetime"):
        miss = int(features[col].isna().sum())
        rows.append({"check": f"missing_{col}", "value": miss, "status": "pass" if miss == 0 else "warn"})
    neg_rec = int((features["recency_days"] < 0).sum())
    rows.append({"check": "negative_recency", "value": neg_rec, "status": "pass" if neg_rec == 0 else "fail"})
    return pd.DataFrame(rows)

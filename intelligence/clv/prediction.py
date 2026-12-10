"""Transparent CLV estimates + optional supervised residual model with CV."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from intelligence import config
from intelligence.data.feature_engineering import build_customer_features
from intelligence.evaluation.model_selection import (
    compare_regressors,
    get_selected,
    metrics_table,
    plot_cv_train_valid_scores,
    plot_pred_vs_actual,
    save_selection_report,
)


FEATURE_COLS = [
    "recency_days",
    "frequency_lifetime",
    "monetary_lifetime",
    "avg_basket_value",
    "purchases_last_30d",
    "purchases_last_90d",
    "spend_last_30d",
    "spend_last_90d",
    "avg_days_between_purchases",
    "tenure_days",
]


def heuristic_clv(
    features: pd.DataFrame,
    margin: float = config.DEFAULT_MARGIN,
    expected_active_months: float = 12.0,
    discount_monthly: float = 0.01,
) -> pd.DataFrame:
    """CLV ≈ monthly_freq * avg_basket * expected_active_months * margin (discounted).

    If margin is assumed, label as profit-based-assumed; else revenue-based when margin=1.
    """
    out = features.copy()
    # monthly purchase frequency from avg interpurchase days
    gap = out["avg_days_between_purchases"].replace(0, np.nan)
    monthly_freq = 30.0 / gap
    monthly_freq = monthly_freq.fillna(
        out["purchases_last_90d"].clip(lower=0) / 3.0
    )
    monthly_rev = monthly_freq * out["avg_basket_value"].fillna(0)
    # closed-form annuity discount
    if discount_monthly > 0:
        t = np.arange(1, int(expected_active_months) + 1)
        disc = np.sum(1.0 / ((1 + discount_monthly) ** t))
        out["clv_revenue"] = monthly_rev * disc
    else:
        out["clv_revenue"] = monthly_rev * expected_active_months
    out["clv_profit_assumed"] = out["clv_revenue"] * margin
    out["clv_margin_assumed"] = margin
    out["clv_type"] = "profit_based_assumed_margin"
    return out


def future_value_label(
    sales: pd.DataFrame,
    as_of_day: int,
    horizon_days: int = 90,
) -> pd.Series:
    """Observed future revenue in (as_of, as_of+horizon] for temporal validation."""
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    future = sales[(sales["day"] > as_of_day) & (sales["day"] <= as_of_day + horizon_days)]
    return future.groupby(id_col)["sales_value"].sum().rename("future_revenue")


def build_clv_dataset(sales: pd.DataFrame, as_of_days: list[int], horizon_days: int = 90) -> pd.DataFrame:
    max_day = int(sales["day"].max())
    frames = []
    for d in as_of_days:
        if d + horizon_days > max_day:
            continue
        feats = heuristic_clv(build_customer_features(sales, d))
        y = future_value_label(sales, d, horizon_days)
        feats = feats.merge(y, left_on="customer_id", right_index=True, how="left")
        feats["future_revenue"] = feats["future_revenue"].fillna(0.0)
        frames.append(feats)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _matrix(df: pd.DataFrame):
    cols = [c for c in FEATURE_COLS if c in df.columns]
    X = df[cols].replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median(numeric_only=True)).fillna(0)
    return X, cols


def train_clv_models(dataset: pd.DataFrame, train_as_of_max: int, artifact_dir: Path | None = None) -> dict:
    artifact_dir = artifact_dir or (config.ARTIFACTS / "clv")
    artifact_dir.mkdir(parents=True, exist_ok=True)

    days = sorted(dataset["as_of_day"].unique())
    if train_as_of_max not in days:
        train_as_of_max = days[max(0, int(len(days) * 0.7) - 1)]
    train = dataset[dataset["as_of_day"] <= train_as_of_max]
    valid = dataset[dataset["as_of_day"] > train_as_of_max]

    X_train, cols = _matrix(train)
    X_valid, _ = _matrix(valid)
    y_train = train["future_revenue"].astype(float)
    y_valid = valid["future_revenue"].astype(float)

    candidates = {
        "ridge": (
            Pipeline([("scaler", StandardScaler()), ("reg", Ridge())]),
            {"reg__alpha": [0.5, 2.0]},
        ),
        "random_forest": (
            RandomForestRegressor(n_estimators=80, random_state=42, n_jobs=1),
            {"max_depth": [4, 8], "min_samples_leaf": [2, 5]},
        ),
        "gradient_boosting": (
            GradientBoostingRegressor(random_state=42),
            {"n_estimators": [50, 80], "max_depth": [2, 3], "learning_rate": [0.1]},
        ),
    }

    report = compare_regressors(
        candidates, X_train, y_train, X_valid, y_valid, task="clv"
    )
    selected = get_selected(report)
    pred = selected.estimator.predict(X_valid)

    save_selection_report(report, artifact_dir / "selection_report.json")
    metrics_table(report).to_csv(artifact_dir / "metrics_comparison.csv", index=False)
    plot_pred_vs_actual(y_valid, pred, artifact_dir / "clv_pred_vs_actual.png")
    plot_cv_train_valid_scores(
        selected.search,
        artifact_dir / f"clv_{selected.name}_cv_curves.png",
        title=f"CLV CV train vs valid — {selected.name}",
    )
    joblib.dump(
        {"model": selected.estimator, "features": cols, "report": report.to_dict()},
        artifact_dir / "selected_model.joblib",
    )

    # heuristic baseline MAE for comparison
    heur_mae = float(np.mean(np.abs(valid["clv_revenue"] - y_valid)))
    with open(artifact_dir / "heuristic_baseline.json", "w", encoding="utf-8") as f:
        import json

        json.dump({"holdout_mae_clv_revenue_vs_future": heur_mae}, f, indent=2)

    latest_day = int(dataset["as_of_day"].max())
    latest = dataset[dataset["as_of_day"] == latest_day].copy()
    Xl, _ = _matrix(latest)
    latest["clv_pred_future_revenue"] = selected.estimator.predict(Xl)
    latest[
        [
            "tenant_id",
            "customer_id",
            "as_of_day",
            "clv_revenue",
            "clv_profit_assumed",
            "clv_pred_future_revenue",
        ]
    ].to_parquet(artifact_dir / "clv_scores.parquet", index=False)

    return {
        "report": report,
        "metrics_table": metrics_table(report),
        "selected": selected.name,
        "heuristic_holdout_mae": heur_mae,
        "scores": latest,
        "artifact_dir": artifact_dir,
    }

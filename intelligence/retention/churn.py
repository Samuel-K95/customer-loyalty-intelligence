"""Churn / inactivity prediction with multi-model GridSearchCV."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from intelligence import config
from intelligence.data.feature_engineering import build_customer_features
from intelligence.evaluation.model_selection import (
    compare_classifiers,
    get_selected,
    metrics_table,
    plot_cv_train_valid_scores,
    plot_roc_pr_calibration,
    save_selection_report,
)


FEATURE_COLS = [
    "recency_days",
    "frequency_lifetime",
    "monetary_lifetime",
    "avg_basket_value",
    "median_basket_value",
    "tenure_days",
    "avg_days_between_purchases",
    "std_days_between_purchases",
    "n_unique_products",
    "n_unique_categories",
    "purchases_last_7d",
    "purchases_last_30d",
    "purchases_last_90d",
    "spend_last_7d",
    "spend_last_30d",
    "spend_last_90d",
    "spend_trend_30d",
    "visit_trend_30d",
]


def make_churn_label(
    sales: pd.DataFrame,
    as_of_day: int,
    horizon_days: int = 30,
) -> pd.Series:
    """1 if customer makes NO purchase in (as_of_day, as_of_day+horizon]."""
    id_col = "customer_id" if "customer_id" in sales.columns else "household_key"
    future = sales[
        (sales["day"] > as_of_day) & (sales["day"] <= as_of_day + horizon_days)
    ]
    active = set(future[id_col].unique())
    hist = sales[sales["day"] <= as_of_day]
    customers = hist[id_col].unique()
    return pd.Series(
        {c: 0 if c in active else 1 for c in customers}, name="churned"
    )


def build_churn_dataset(
    sales: pd.DataFrame,
    as_of_days: list[int],
    horizon_days: int = 30,
) -> pd.DataFrame:
    """Stack multiple observation dates for temporal modeling."""
    frames = []
    max_day = int(sales["day"].max())
    for d in as_of_days:
        if d + horizon_days > max_day:
            continue
        feats = build_customer_features(sales, d)
        labels = make_churn_label(sales, d, horizon_days)
        feats = feats.merge(
            labels.rename("churned"),
            left_on="customer_id",
            right_index=True,
            how="inner",
        )
        frames.append(feats)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def _matrix(df: pd.DataFrame):
    cols = [c for c in FEATURE_COLS if c in df.columns]
    X = df[cols].replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.median(numeric_only=True)).fillna(0)
    return X, cols


def train_churn_models(
    dataset: pd.DataFrame,
    train_as_of_max: int,
    artifact_dir: Path | None = None,
) -> dict:
    """Compare LR / RF / GBM with GridSearchCV; save selected model + curves."""
    artifact_dir = artifact_dir or (config.ARTIFACTS / "churn")
    artifact_dir.mkdir(parents=True, exist_ok=True)

    train = dataset[dataset["as_of_day"] <= train_as_of_max]
    valid = dataset[dataset["as_of_day"] > train_as_of_max]
    if train.empty or valid.empty:
        # fallback: last 20% of rows by as_of_day
        days = sorted(dataset["as_of_day"].unique())
        cut = days[max(0, int(len(days) * 0.7) - 1)]
        train = dataset[dataset["as_of_day"] <= cut]
        valid = dataset[dataset["as_of_day"] > cut]

    X_train, cols = _matrix(train)
    X_valid, _ = _matrix(valid)
    y_train = train["churned"].astype(int)
    y_valid = valid["churned"].astype(int)

    candidates = {
        "logistic_regression": (
            Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(max_iter=500, class_weight="balanced"),
                    ),
                ]
            ),
            {"clf__C": [0.5, 2.0]},
        ),
        "random_forest": (
            RandomForestClassifier(
                n_estimators=80, class_weight="balanced", random_state=42, n_jobs=1
            ),
            {"max_depth": [4, 8], "min_samples_leaf": [2, 5]},
        ),
        "gradient_boosting": (
            GradientBoostingClassifier(random_state=42),
            {"n_estimators": [50, 80], "max_depth": [2, 3], "learning_rate": [0.1]},
        ),
    }

    report = compare_classifiers(
        candidates, X_train, y_train, X_valid, y_valid, scoring="roc_auc", task="churn"
    )
    selected = get_selected(report)
    proba = selected.estimator.predict_proba(X_valid)[:, 1]

    save_selection_report(report, artifact_dir / "selection_report.json")
    metrics_table(report).to_csv(artifact_dir / "metrics_comparison.csv", index=False)
    plot_roc_pr_calibration(y_valid, proba, artifact_dir, prefix="churn")
    plot_cv_train_valid_scores(
        selected.search,
        artifact_dir / f"churn_{selected.name}_cv_curves.png",
        title=f"Churn CV train vs valid — {selected.name}",
    )

    joblib.dump(
        {"model": selected.estimator, "features": cols, "report": report.to_dict()},
        artifact_dir / "selected_model.joblib",
    )

    # score all latest as_of rows
    latest_day = int(dataset["as_of_day"].max())
    latest = dataset[dataset["as_of_day"] == latest_day].copy()
    Xl, _ = _matrix(latest)
    latest["churn_proba"] = selected.estimator.predict_proba(Xl)[:, 1]
    latest[["tenant_id", "customer_id", "as_of_day", "churn_proba"]].to_parquet(
        artifact_dir / "churn_scores.parquet", index=False
    )

    return {
        "report": report,
        "metrics_table": metrics_table(report),
        "selected": selected.name,
        "feature_cols": cols,
        "scores": latest,
        "artifact_dir": artifact_dir,
    }

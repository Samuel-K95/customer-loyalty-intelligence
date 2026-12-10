"""Offline training pipeline — produces artifacts for API/dashboard.

Run from repo root:  python scripts/train_all.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intelligence import config
from intelligence.data.feature_engineering import (
    build_customer_features,
    feature_quality_checks,
    persist_features,
)
from intelligence.data.ingestion import load_all
from intelligence.segmentation.clustering import fit_kmeans, save_clustering_report
from intelligence.segmentation.rfm import rfm_table, segment_summary
from intelligence.retention.churn import build_churn_dataset, train_churn_models
from intelligence.retention.cohort import cohort_retention, cohort_revenue
from intelligence.clv.prediction import build_clv_dataset, heuristic_clv, train_clv_models
from intelligence.recommendations.collaborative_filtering import persist_recommendation_artifact
from intelligence.uplift.modeling import fit_t_learner, load_criteo
from intelligence.optimization.rewards import greedy_allocate, persist_allocation


def main():
    print(config.DISCLAIMER)
    print("Loading sales…")
    sales = load_all()["sales"]
    max_day = int(sales["day"].max())
    as_of = max_day - 35  # leave horizon room
    print(f"sales={sales.shape}, as_of_day={as_of}, max_day={max_day}")

    # Features
    feats = build_customer_features(sales, as_of)
    print("feature quality:\n", feature_quality_checks(feats))
    persist_features(feats)
    print("features:", feats.shape)

    # RFM + KMeans
    rfm = rfm_table(sales, as_of)
    rfm.to_parquet(config.ARTIFACTS / "segmentation" / "rfm.parquet", index=False)
    segment_summary(rfm).to_csv(config.ARTIFACTS / "segmentation" / "rfm_summary.csv", index=False)
    clustered, k_report = fit_kmeans(feats)
    save_clustering_report(k_report)
    clustered.to_parquet(config.ARTIFACTS / "segmentation" / "kmeans_assignments.parquet", index=False)
    print("kmeans k=", k_report["k"], "silhouette=", k_report["silhouette"])

    # Churn — few observation dates for prototype speed
    day_min = int(sales["day"].min())
    as_of_days = list(range(day_min + 120, as_of + 1, 60))[:5]
    if not as_of_days:
        as_of_days = [as_of]
    print("as_of_days", as_of_days, flush=True)
    churn_ds = build_churn_dataset(sales, as_of_days, horizon_days=30)
    print("churn dataset", churn_ds.shape)
    cut = sorted(churn_ds["as_of_day"].unique())
    train_cut = cut[max(0, int(len(cut) * 0.7) - 1)]
    churn_out = train_churn_models(churn_ds, train_cut)
    print("churn selected:", churn_out["selected"])
    print(churn_out["metrics_table"])

    # CLV
    clv_ds = build_clv_dataset(sales, as_of_days, horizon_days=90)
    print("clv dataset", clv_ds.shape)
    cut = sorted(clv_ds["as_of_day"].unique())
    train_cut = cut[max(0, int(len(cut) * 0.7) - 1)]
    clv_out = train_clv_models(clv_ds, train_cut)
    print("clv selected:", clv_out["selected"], "heur_mae", clv_out["heuristic_holdout_mae"])

    # Cohorts
    table, heatmap = cohort_retention(sales, period_days=30, max_periods=6)
    table.to_csv(config.ARTIFACTS / "segmentation" / "cohort_retention_long.csv", index=False)
    heatmap.to_csv(config.ARTIFACTS / "segmentation" / "cohort_retention_heatmap.csv")
    cohort_revenue(sales).to_csv(config.ARTIFACTS / "segmentation" / "cohort_revenue.csv", index=False)

    # Recommendations
    rec_dir = persist_recommendation_artifact(sales, as_of, n_customers=80)
    print("recs:", rec_dir)

    # Uplift (Criteo separate)
    print("Fitting Criteo T-learner…")
    criteo = load_criteo()
    uplift_report = fit_t_learner(criteo)
    print("uplift holdout:", uplift_report.get("holdout"))

    # Rewards
    scores = churn_out["scores"].merge(
        clv_out["scores"][["customer_id", "clv_profit_assumed", "clv_revenue"]],
        on="customer_id",
        how="left",
    )
    scores = scores.merge(
        rfm[["household_key", "segment", "monetary"]].rename(
            columns={"household_key": "customer_id"}
        ),
        on="customer_id",
        how="left",
    )
    if "spend_last_30d" in scores.columns:
        scores["monthly_spend"] = scores["spend_last_30d"].fillna(0)
    else:
        scores["monthly_spend"] = scores["clv_revenue"].fillna(100) / 12.0
    scores["department"] = "BAKERY"
    scores["clv"] = scores["clv_profit_assumed"]
    alloc = greedy_allocate(scores.head(200), budget=2000.0, reward_rate=0.01)
    persist_allocation(alloc, budget=2000.0)
    print("allocated", len(alloc))

    summary = {
        "as_of_day": as_of,
        "n_customers_features": len(feats),
        "churn_model": churn_out["selected"],
        "clv_model": clv_out["selected"],
        "kmeans_k": k_report["k"],
        "uplift_qini": uplift_report.get("holdout", {}).get("qini"),
        "n_reward_allocations": len(alloc),
        "disclaimer": config.DISCLAIMER,
    }
    (config.ARTIFACTS / "pipeline_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print("DONE", summary)


if __name__ == "__main__":
    main()

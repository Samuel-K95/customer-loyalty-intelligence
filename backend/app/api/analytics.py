from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Header, HTTPException

from backend.app.services.json_safe import json_safe, records_safe
from backend.app.services.load_artifacts import _json, _read, load_overview
from intelligence import config

router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


def _tenant(x_tenant_id: str | None) -> str:
    return x_tenant_id or config.TENANT_ID


@router.get("/overview")
def overview(x_tenant_id: str | None = Header(default=None)):
    return json_safe(load_overview(_tenant(x_tenant_id)))


@router.get("/segments")
def segments(x_tenant_id: str | None = Header(default=None)):
    rfm = _read(config.ARTIFACTS / "segmentation" / "rfm.parquet")
    if rfm is None:
        raise HTTPException(404, "RFM artifact missing — run scripts/train_all.py")
    summary = (
        rfm.groupby("segment")
        .agg(
            n_customers=("household_key", "nunique"),
            avg_recency=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            avg_monetary=("monetary", "mean"),
        )
        .reset_index()
    )
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "segments": summary.to_dict(orient="records"),
            "kmeans": _json(config.ARTIFACTS / "segmentation" / "kmeans_report.json"),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/churn")
def churn(x_tenant_id: str | None = Header(default=None)):
    scores = _read(config.ARTIFACTS / "churn" / "churn_scores.parquet")
    if scores is None:
        raise HTTPException(404, "Churn artifact missing")
    dist = {
        str(k): int(v)
        for k, v in scores["churn_proba"].round(1).value_counts().sort_index().items()
    }
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "n_at_risk": int((scores["churn_proba"] >= 0.5).sum()),
            "mean_proba": float(scores["churn_proba"].mean()),
            "distribution": dist,
            "top_risk": records_safe(
                scores.sort_values("churn_proba", ascending=False), 25
            ),
            "model": _json(config.ARTIFACTS / "churn" / "selection_report.json"),
            "metrics_table": _read_csv(config.ARTIFACTS / "churn" / "metrics_comparison.csv"),
            "curve_paths": {
                "roc": str(config.ARTIFACTS / "churn" / "churn_roc.png"),
                "pr": str(config.ARTIFACTS / "churn" / "churn_pr.png"),
                "calibration": str(config.ARTIFACTS / "churn" / "churn_calibration.png"),
            },
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/clv")
def clv(x_tenant_id: str | None = Header(default=None)):
    scores = _read(config.ARTIFACTS / "clv" / "clv_scores.parquet")
    if scores is None:
        raise HTTPException(404, "CLV artifact missing")
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "avg_clv_profit_assumed": float(scores["clv_profit_assumed"].mean()),
            "avg_clv_revenue": float(scores["clv_revenue"].mean()),
            "top": records_safe(
                scores.sort_values("clv_profit_assumed", ascending=False), 25
            ),
            "model": _json(config.ARTIFACTS / "clv" / "selection_report.json"),
            "metrics_table": _read_csv(config.ARTIFACTS / "clv" / "metrics_comparison.csv"),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/cohorts")
def cohorts(x_tenant_id: str | None = Header(default=None)):
    heat = config.ARTIFACTS / "segmentation" / "cohort_retention_heatmap.csv"
    if not heat.exists():
        raise HTTPException(404, "Cohort artifact missing")
    df = pd.read_csv(heat, index_col=0)
    # Replace NaN/Inf before to_dict — JSON cannot encode them
    cleaned = df.replace([float("inf"), float("-inf")], pd.NA)
    heatmap = cleaned.where(pd.notnull(cleaned), None).astype(object).to_dict()
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "heatmap": heatmap,
            "definition": (
                "Monthly activity retention by first-purchase cohort "
                "(not subscription retention)."
            ),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/products")
def products(x_tenant_id: str | None = Header(default=None)):
    recs = _read(config.ARTIFACTS / "recommendations" / "product_recommendations.parquet")
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "metrics": _json(config.ARTIFACTS / "recommendations" / "metrics.json"),
            "sample": records_safe(recs, 50),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/reward-economics")
def reward_economics(x_tenant_id: str | None = Header(default=None)):
    alloc = _read(config.ARTIFACTS / "rewards" / "reward_allocations.parquet")
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "summary": _json(config.ARTIFACTS / "rewards" / "allocation_summary.json"),
            "allocations": records_safe(alloc, 100),
            "uplift_note": _json(config.ARTIFACTS / "uplift" / "selection_report.json"),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/uplift")
def uplift(x_tenant_id: str | None = Header(default=None)):
    return json_safe(
        {
            "tenant_id": _tenant(x_tenant_id),
            "report": _json(config.ARTIFACTS / "uplift" / "selection_report.json"),
            "warning": "Criteo advertising data only — not grocery customers.",
            "disclaimer": config.DISCLAIMER,
        }
    )


def _read_csv(path: Path):
    if path.exists():
        return records_safe(pd.read_csv(path))
    return []

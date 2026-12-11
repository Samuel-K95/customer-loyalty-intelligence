"""Load offline artifacts into DB / memory for the API."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from sqlalchemy.orm import Session

from backend.app.database.models import (
    CustomerFeature,
    CustomerPrediction,
    CustomerSegment,
    ProductRecommendation,
    RewardAllocation,
)
from intelligence import config


def _read(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    if path.suffix == ".csv":
        return pd.read_csv(path)
    return None


def load_overview(tenant_id: str = config.TENANT_ID) -> dict:
    summary_path = config.ARTIFACTS / "pipeline_summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    feats = _read(config.DATA_FEATURES / "customer_features.parquet")
    churn = _read(config.ARTIFACTS / "churn" / "churn_scores.parquet")
    clv = _read(config.ARTIFACTS / "clv" / "clv_scores.parquet")
    rfm = _read(config.ARTIFACTS / "segmentation" / "rfm.parquet")
    alloc = _read(config.ARTIFACTS / "rewards" / "reward_allocations.parquet")
    return {
        "tenant_id": tenant_id,
        "disclaimer": config.DISCLAIMER,
        "pipeline": summary,
        "n_customers": int(len(feats)) if feats is not None else 0,
        "n_at_risk": int((churn["churn_proba"] >= 0.5).sum()) if churn is not None else 0,
        "avg_clv": float(clv["clv_profit_assumed"].mean()) if clv is not None else None,
        "n_segments": int(rfm["segment"].nunique()) if rfm is not None else 0,
        "reward_cost": float(alloc["reward_cost"].sum()) if alloc is not None and len(alloc) else 0.0,
        "model_cards": {
            "churn": _json(config.ARTIFACTS / "churn" / "selection_report.json"),
            "clv": _json(config.ARTIFACTS / "clv" / "selection_report.json"),
            "uplift": _json(config.ARTIFACTS / "uplift" / "selection_report.json"),
            "kmeans": _json(config.ARTIFACTS / "segmentation" / "kmeans_report.json"),
            "recommendations": _json(config.ARTIFACTS / "recommendations" / "metrics.json"),
            "rewards": _json(config.ARTIFACTS / "rewards" / "allocation_summary.json"),
        },
    }


def _json(path: Path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def get_customer_profile(customer_id: str, tenant_id: str = config.TENANT_ID) -> dict | None:
    cid = int(customer_id) if str(customer_id).isdigit() else customer_id
    feats = _read(config.DATA_FEATURES / "customer_features.parquet")
    rfm = _read(config.ARTIFACTS / "segmentation" / "rfm.parquet")
    churn = _read(config.ARTIFACTS / "churn" / "churn_scores.parquet")
    clv = _read(config.ARTIFACTS / "clv" / "clv_scores.parquet")
    recs = _read(config.ARTIFACTS / "recommendations" / "product_recommendations.parquet")
    if feats is None:
        return None
    row = feats[feats["customer_id"] == cid]
    if row.empty:
        return None
    profile = row.iloc[0].to_dict()
    profile["tenant_id"] = tenant_id
    if rfm is not None:
        r = rfm[rfm["household_key"] == cid]
        if not r.empty:
            profile["segment"] = r.iloc[0]["segment"]
            profile["rfm"] = r.iloc[0][["r_score", "f_score", "m_score", "recency_days", "frequency", "monetary"]].to_dict()
    if churn is not None:
        c = churn[churn["customer_id"] == cid]
        if not c.empty:
            profile["churn_proba"] = float(c.iloc[0]["churn_proba"])
    if clv is not None:
        c = clv[clv["customer_id"] == cid]
        if not c.empty:
            profile["clv"] = c.iloc[0][
                ["clv_revenue", "clv_profit_assumed", "clv_pred_future_revenue"]
            ].to_dict()
    if recs is not None:
        profile["recommendations"] = recs[recs["customer_id"] == cid].head(10).to_dict(orient="records")
    return profile


def sync_artifacts_to_db(db: Session, tenant_id: str = config.TENANT_ID) -> dict:
    """Optional persistence of key artifact tables."""
    from backend.app.database.db import Base, engine

    Base.metadata.create_all(bind=engine)
    counts = {}

    feats = _read(config.DATA_FEATURES / "customer_features.parquet")
    if feats is not None:
        db.query(CustomerFeature).filter(CustomerFeature.tenant_id == tenant_id).delete()
        for _, r in feats.head(2000).iterrows():
            db.add(
                CustomerFeature(
                    tenant_id=tenant_id,
                    customer_id=str(r["customer_id"]),
                    as_of_day=int(r["as_of_day"]),
                    recency_days=float(r["recency_days"]),
                    frequency_lifetime=float(r["frequency_lifetime"]),
                    monetary_lifetime=float(r["monetary_lifetime"]),
                    avg_basket_value=float(r["avg_basket_value"]),
                    payload_json=r.to_json(),
                )
            )
        counts["customer_features"] = min(len(feats), 2000)

    rfm = _read(config.ARTIFACTS / "segmentation" / "rfm.parquet")
    km = _read(config.ARTIFACTS / "segmentation" / "kmeans_assignments.parquet")
    if rfm is not None:
        db.query(CustomerSegment).filter(CustomerSegment.tenant_id == tenant_id).delete()
        km_map = {}
        if km is not None and "customer_id" in km.columns:
            km_map = dict(zip(km["customer_id"], km["kmeans_cluster"]))
        for _, r in rfm.iterrows():
            cid = r["household_key"]
            db.add(
                CustomerSegment(
                    tenant_id=tenant_id,
                    customer_id=str(cid),
                    segment=str(r["segment"]),
                    r_score=int(r["r_score"]),
                    f_score=int(r["f_score"]),
                    m_score=int(r["m_score"]),
                    kmeans_cluster=int(km_map[cid]) if cid in km_map else None,
                )
            )
        counts["customer_segments"] = len(rfm)

    churn = _read(config.ARTIFACTS / "churn" / "churn_scores.parquet")
    clv = _read(config.ARTIFACTS / "clv" / "clv_scores.parquet")
    if churn is not None:
        db.query(CustomerPrediction).filter(CustomerPrediction.tenant_id == tenant_id).delete()
        merged = churn
        if clv is not None:
            merged = churn.merge(clv, on=["customer_id", "tenant_id", "as_of_day"], how="left", suffixes=("", "_clv"))
        for _, r in merged.iterrows():
            db.add(
                CustomerPrediction(
                    tenant_id=tenant_id,
                    customer_id=str(r["customer_id"]),
                    churn_proba=float(r["churn_proba"]),
                    clv_revenue=float(r["clv_revenue"]) if "clv_revenue" in r and pd_notna(r.get("clv_revenue")) else None,
                    clv_profit_assumed=float(r["clv_profit_assumed"]) if "clv_profit_assumed" in r and pd_notna(r.get("clv_profit_assumed")) else None,
                    clv_pred_future_revenue=float(r["clv_pred_future_revenue"]) if "clv_pred_future_revenue" in r and pd_notna(r.get("clv_pred_future_revenue")) else None,
                )
            )
        counts["customer_predictions"] = len(merged)

    recs = _read(config.ARTIFACTS / "recommendations" / "product_recommendations.parquet")
    if recs is not None:
        db.query(ProductRecommendation).filter(ProductRecommendation.tenant_id == tenant_id).delete()
        for _, r in recs.iterrows():
            db.add(
                ProductRecommendation(
                    tenant_id=tenant_id,
                    customer_id=str(r["customer_id"]),
                    product_id=str(r["product_id"]),
                    score=float(r["score"]),
                    type=str(r["type"]),
                    reason=str(r.get("reason", "")),
                )
            )
        counts["product_recommendations"] = len(recs)

    alloc = _read(config.ARTIFACTS / "rewards" / "reward_allocations.parquet")
    if alloc is not None and len(alloc):
        db.query(RewardAllocation).filter(RewardAllocation.tenant_id == tenant_id).delete()
        for _, r in alloc.iterrows():
            db.add(
                RewardAllocation(
                    tenant_id=tenant_id,
                    customer_id=str(r["customer_id"]),
                    reward_rate=float(r.get("reward_rate", 0)),
                    reward_cost=float(r.get("reward_cost", 0)),
                    net=float(r.get("net", 0)),
                    status=str(r.get("status", "proposed")),
                )
            )
        counts["reward_allocations"] = len(alloc)

    db.commit()
    return counts


def pd_notna(v) -> bool:
    try:
        return v is not None and v == v
    except Exception:
        return False

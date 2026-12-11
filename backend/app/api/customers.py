from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException

from backend.app.services.json_safe import json_safe, records_safe
from backend.app.services.load_artifacts import _read, get_customer_profile
from intelligence import config

router = APIRouter(prefix="/api/v1/customers", tags=["customers"])


@router.get("/{customer_id}/profile")
def profile(customer_id: str, x_tenant_id: str | None = Header(default=None)):
    tenant = x_tenant_id or config.TENANT_ID
    p = get_customer_profile(customer_id, tenant)
    if p is None:
        raise HTTPException(404, f"Customer {customer_id} not found for tenant {tenant}")
    return json_safe(p)


@router.get("/{customer_id}/recommendations")
def recommendations(customer_id: str, x_tenant_id: str | None = Header(default=None)):
    tenant = x_tenant_id or config.TENANT_ID
    recs = _read(config.ARTIFACTS / "recommendations" / "product_recommendations.parquet")
    if recs is None:
        raise HTTPException(404, "Recommendations missing — run train_all.py")
    cid = int(customer_id) if customer_id.isdigit() else customer_id
    rows = recs[recs["customer_id"] == cid]
    return json_safe(
        {
            "customer_id": customer_id,
            "tenant_id": tenant,
            "generated_at": None,
            "recommendations": records_safe(rows),
            "model_version": "recommendations_v1",
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/{customer_id}/offers")
def offers(customer_id: str, x_tenant_id: str | None = Header(default=None)):
    tenant = x_tenant_id or config.TENANT_ID
    alloc = _read(config.ARTIFACTS / "rewards" / "reward_allocations.parquet")
    cid = int(customer_id) if customer_id.isdigit() else customer_id
    offers_out = []
    if alloc is not None and not alloc.empty:
        rows = alloc[alloc["customer_id"] == cid]
        for _, r in rows.iterrows():
            offers_out.append(
                {
                    "offer_id": f"OFFER_{customer_id}",
                    "description": f"Bonus reward rate {float(r.get('reward_rate', 0)):.1%} (draft)",
                    "points": None,
                    "expected_net": r.get("net"),
                    "status": r.get("status", "proposed"),
                }
            )
    return json_safe(
        {
            "customer_id": customer_id,
            "tenant_id": tenant,
            "offers": offers_out,
            "note": "Draft only — HITL approval required before send.",
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/{customer_id}/loyalty")
def loyalty(customer_id: str, x_tenant_id: str | None = Header(default=None)):
    p = get_customer_profile(customer_id, x_tenant_id or config.TENANT_ID)
    if p is None:
        raise HTTPException(404, "Customer not found")
    return json_safe(
        {
            "customer_id": customer_id,
            "segment": p.get("segment"),
            "monetary_lifetime": p.get("monetary_lifetime"),
            "frequency_lifetime": p.get("frequency_lifetime"),
            "churn_proba": p.get("churn_proba"),
            "clv": p.get("clv"),
            "disclaimer": config.DISCLAIMER,
        }
    )

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.db import get_db
from backend.app.database.models import Campaign, DecisionLog
from backend.app.services.json_safe import json_safe
from intelligence import config

router = APIRouter(prefix="/api/v1", tags=["campaigns"])


class CampaignCreate(BaseModel):
    name: str
    segment: str = "At risk"
    department: str = "BAKERY"
    reward_rate: float = 0.01
    budget: float = 1000.0
    payload: dict[str, Any] = Field(default_factory=dict)


class DecisionCreate(BaseModel):
    recommendation_id: str
    decision: str
    reason: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


@router.post("/campaigns")
def create_campaign(
    body: CampaignCreate,
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None),
):
    tenant = x_tenant_id or config.TENANT_ID
    c = Campaign(
        tenant_id=tenant,
        name=body.name,
        segment=body.segment,
        department=body.department,
        reward_rate=body.reward_rate,
        budget=body.budget,
        status="draft",
        payload_json=json.dumps(body.payload),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return json_safe(
        {
            "id": c.id,
            "tenant_id": tenant,
            "status": c.status,
            "message": "Campaign draft stored. Delivery disabled in prototype.",
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/campaigns")
def list_campaigns(
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None),
):
    tenant = x_tenant_id or config.TENANT_ID
    rows = db.query(Campaign).filter(Campaign.tenant_id == tenant).all()
    return json_safe(
        [
            {
                "id": r.id,
                "name": r.name,
                "segment": r.segment,
                "department": r.department,
                "reward_rate": r.reward_rate,
                "budget": r.budget,
                "status": r.status,
            }
            for r in rows
        ]
    )


@router.post("/experiments")
def create_experiment(body: dict[str, Any], x_tenant_id: str | None = Header(default=None)):
    return json_safe(
        {
            "tenant_id": x_tenant_id or config.TENANT_ID,
            "status": "configured_stub",
            "config": body,
            "message": "Experiment config accepted (prototype stub). Use holdout reserved before send.",
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.get("/experiments/{experiment_id}/results")
def experiment_results(experiment_id: str, x_tenant_id: str | None = Header(default=None)):
    uplift = config.ARTIFACTS / "uplift" / "selection_report.json"
    report = json.loads(uplift.read_text(encoding="utf-8")) if uplift.exists() else {}
    return json_safe(
        {
            "experiment_id": experiment_id,
            "tenant_id": x_tenant_id or config.TENANT_ID,
            "note": "Grocery RCT results not available. Showing separate Criteo methodology metrics for demo only.",
            "criteo_methodology_metrics": report.get("holdout"),
            "disclaimer": config.DISCLAIMER,
        }
    )


@router.post("/decisions")
def log_decision(
    body: DecisionCreate,
    db: Session = Depends(get_db),
    x_tenant_id: str | None = Header(default=None),
):
    tenant = x_tenant_id or config.TENANT_ID
    row = DecisionLog(
        tenant_id=tenant,
        recommendation_id=body.recommendation_id,
        decision=body.decision,
        reason=body.reason,
        payload_json=json.dumps(body.payload),
    )
    db.add(row)
    db.commit()
    return {"ok": True, "id": row.id}

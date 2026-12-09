"""Combine model outputs into an actionable recommendation (HITL required)."""

from __future__ import annotations

from typing import Any

from intelligence.decision.approvals import decide
from intelligence.decision.recommend import build_recommendation, render_brief
from intelligence.optimization.offers import plan_offer
from intelligence.optimization.rewards import expected_incremental_profit


def build_customer_decision(
    customer_id,
    segment: str,
    churn_proba: float,
    clv: float,
    monthly_spend: float,
    department: str,
    reward_rate: float,
    recommendations: list[dict],
    assumptions: list[str] | None = None,
) -> dict[str, Any]:
    """Return suggested action + economics. Does not auto-send."""
    margin_map = {"BAKERY": 0.35, "GROCERY": 0.12, "PRODUCE": 0.28}
    margin = margin_map.get(department, 0.15)
    assumed_lift = float(min(0.20, 0.05 + 0.1 * churn_proba))
    eco = expected_incremental_profit(monthly_spend, margin, reward_rate, assumed_lift)

    if churn_proba >= 0.6 and eco["net"] > 0 and not eco["impossible"]:
        action = "propose_retention_offer"
        rationale = (
            f"Customer {customer_id} is at elevated churn risk ({churn_proba:.0%}) "
            f"with assumed CLV {clv:.0f}. Expected net at lift {assumed_lift:.0%} is {eco['net']:.1f}."
        )
    elif eco["net"] <= 0 or eco["impossible"]:
        action = "do_not_incentivize"
        rationale = "Offer economics fail break-even / margin guard under assumed lift."
    else:
        action = "monitor"
        rationale = "Risk moderate; monitor before spending reward budget."

    return {
        "customer_id": customer_id,
        "segment": segment,
        "churn_proba": churn_proba,
        "clv": clv,
        "action": action,
        "rationale": rationale,
        "department": department,
        "reward_rate": reward_rate,
        "assumed_lift": assumed_lift,
        "economics": eco,
        "recommendations": recommendations[:5],
        "assumptions": assumptions
        or [
            "Margins assumed / illustrative.",
            "Assumed lift is a proxy from churn probability — not a causal uplift score from grocery RCT.",
            "HITL approval required before any customer-facing send.",
        ],
        "auto_sent": False,
    }


def offer_plan_to_hitl(rfm, sales, segment, department, reward_rate, as_of_week, rec_id="REC-DECISION"):
    """Bridge existing offer planner + recommendation brief + approval API."""
    offer = plan_offer(rfm, sales, segment, department, reward_rate, as_of_week)
    rec = build_recommendation(rec_id, offer)
    rec["margin"] = offer.margin
    brief = render_brief(rec)
    return {"offer": offer, "recommendation": rec, "brief": brief, "decide": decide}

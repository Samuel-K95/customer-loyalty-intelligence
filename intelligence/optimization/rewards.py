"""Budget-constrained greedy reward allocation (not globally optimal)."""

from __future__ import annotations

from pathlib import Path

import json
import numpy as np
import pandas as pd

from intelligence import config
from intelligence.optimization.breakeven import break_even_lift, evaluate_lift
from intelligence.optimization.offers import department_margin, margin_guard


def expected_incremental_profit(
    monthly_spend: float,
    margin: float,
    reward_rate: float,
    assumed_lift: float,
    breakage: float = config.DEFAULT_BREAKAGE,
) -> dict:
    res = evaluate_lift(
        S=max(monthly_spend, 1.0),
        m=margin,
        r=reward_rate,
        L=assumed_lift,
        b=breakage,
        c=0.0,
    )
    return {
        "extra_margin": res.extra_margin,
        "reward_cost": res.reward_cost,
        "net": res.net,
        "break_even_lift": res.break_even_lift,
        "impossible": res.impossible,
    }


def greedy_allocate(
    candidates: pd.DataFrame,
    budget: float,
    reward_rate: float = 0.01,
    default_margin: float = config.DEFAULT_MARGIN,
) -> pd.DataFrame:
    """Rank by expected net incremental profit; allocate while budget remains.

    Expected columns on candidates:
      customer_id, monthly_spend, churn_proba, clv, segment, department (optional)
    Assumed lift proxy: 0.05 + 0.10 * churn_proba (illustrative only).
    """
    rows = []
    remaining = budget
    df = candidates.copy()
    df["assumed_lift"] = 0.05 + 0.10 * df.get("churn_proba", pd.Series(0, index=df.index)).fillna(0)
    df["assumed_lift"] = df["assumed_lift"].clip(0.02, 0.20)
    df["margin"] = df.apply(
        lambda r: department_margin(r["department"]) if "department" in r and pd.notna(r.get("department")) else default_margin,
        axis=1,
    )
    economics = []
    for _, r in df.iterrows():
        eco = expected_incremental_profit(
            float(r.get("monthly_spend", config.DEFAULT_BASELINE_MONTHLY_SPEND)),
            float(r["margin"]),
            reward_rate,
            float(r["assumed_lift"]),
        )
        economics.append(eco)
    eco_df = pd.DataFrame(economics)
    df = pd.concat([df.reset_index(drop=True), eco_df], axis=1)
    df = df.sort_values("net", ascending=False)

    allocated = []
    for _, r in df.iterrows():
        cost = float(r["reward_cost"])
        be = r["break_even_lift"]
        guard = margin_guard(
            reward_rate=reward_rate,
            margin=float(r["margin"]),
            break_even_L=float(be) if np.isfinite(be) else float("inf"),
            projected_reward_liability=cost,
            segment_size=max(int(r.get("segment_size", 100)), 1),
            weekly_budget=remaining,
        )
        if not guard.passed or cost > remaining or r["net"] <= 0:
            continue
        remaining -= cost
        allocated.append(
            {
                **r.to_dict(),
                "reward_rate": reward_rate,
                "allocated": True,
                "guard_reasons": guard.reasons,
                "status": "proposed",
            }
        )
        if remaining <= 0:
            break

    out = pd.DataFrame(allocated)
    return out


def persist_allocation(allocation: pd.DataFrame, budget: float, artifact_dir: Path | None = None) -> Path:
    artifact_dir = artifact_dir or (config.ARTIFACTS / "rewards")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    allocation.to_parquet(artifact_dir / "reward_allocations.parquet", index=False)
    summary = {
        "budget": budget,
        "n_allocated": int(len(allocation)),
        "total_reward_cost": float(allocation["reward_cost"].sum()) if len(allocation) else 0.0,
        "total_expected_net": float(allocation["net"].sum()) if len(allocation) else 0.0,
        "budget_utilization": float(allocation["reward_cost"].sum() / budget) if budget and len(allocation) else 0.0,
        "method": "greedy_by_expected_net",
        "note": "Heuristic allocation — not globally optimal. Assumed lifts and margins.",
    }
    (artifact_dir / "allocation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return artifact_dir

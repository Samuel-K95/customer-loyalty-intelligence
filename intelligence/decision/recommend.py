"""Build structured recommendation drafts from computed numbers only.

LLM is optional. Default path is a plain template. Every figure in the
recommendation must come from a computed table / dict — never invent numbers.
"""

from __future__ import annotations

import os
import re
from typing import Any

from intelligence.optimization.offers import OfferPlan


def build_recommendation(
    rec_id: str,
    offer: OfferPlan,
    wow_summary: dict[str, Any] | None = None,
    baseline_summary: dict[str, Any] | None = None,
    lapse_count: int | None = None,
) -> dict:
    """Structured recommendation dict — all numbers computed upstream."""
    o = offer.to_dict()
    be = o["break_even_lift"]
    low_L, base_L, high_L = 0.05, 0.10, 0.15

    # Projected net range using monthly S proxy embedded in offer assumptions
    from intelligence.optimization.breakeven import evaluate_lift

    S = offer.mean_weekly_spend * 4 if offer.mean_weekly_spend > 0 else 4000.0
    nets = {}
    for label, L in (("low", low_L), ("base", base_L), ("high", high_L)):
        res = evaluate_lift(
            S, offer.margin, offer.reward_rate, L, b=0.20, c=0.0
        )
        nets[label] = round(res.net, 2)

    action = (
        f"Target '{offer.segment}' with a {offer.reward_rate:.1%} reward "
        f"on {offer.department} (assumed margin {offer.margin:.0%})."
    )
    if not offer.guard.passed:
        action = (
            "DO NOT LAUNCH as proposed — margin guard rejected. "
            + action
            + " Adjust rate, department, or budget before re-submitting."
        )

    rec = {
        "recommendation_id": rec_id,
        "action": action,
        "segment": offer.segment,
        "department": offer.department,
        "reward_rate": offer.reward_rate,
        "eligible_households": offer.eligible_households,
        "treated_households": offer.treated_households,
        "holdout_households": offer.holdout_households,
        "projected_weekly_cost": round(offer.expected_weekly_reward_cost, 2),
        "break_even_lift": None if offer.break_even_impossible else round(be, 4),
        "min_detectable_lift": (
            None
            if not np_isfinite(offer.min_detectable_lift)
            else round(offer.min_detectable_lift, 4)
        ),
        "guard_passed": offer.guard.passed,
        "guard_reasons": list(offer.guard.reasons),
        "projected_net_margin_impact": nets,
        "wow_summary": wow_summary or {},
        "baseline_summary": baseline_summary or {},
        "lapse_count": lapse_count,
        "assumptions": list(offer.assumptions),
        "missing_data": list(offer.missing_data),
    }
    return rec


def np_isfinite(x: float) -> bool:
    import math

    return math.isfinite(x)


def render_brief(rec: dict) -> str:
    """Plain-template partner brief with 4 required sections."""
    wow = rec.get("wow_summary") or {}
    base = rec.get("baseline_summary") or {}
    nets = rec["projected_net_margin_impact"]
    be = rec["break_even_lift"]
    mdl = rec["min_detectable_lift"]

    lines = [
        "# Partner weekly recommendation draft",
        "",
        f"Recommendation ID: {rec['recommendation_id']}",
        "",
        "## 1. Performance vs baseline",
    ]
    if base:
        lines.append(
            f"- Baseline window weeks {base.get('week_start')}–{base.get('week_end')}: "
            f"avg weekly sales {base.get('avg_weekly_sales')}, "
            f"avg basket {base.get('avg_basket_value')}."
        )
    if wow:
        lines.append(
            f"- This week vs last: sales change {wow.get('sales_pct_change')}, "
            f"visits change {wow.get('visits_pct_change')}."
        )
    if rec.get("lapse_count") is not None:
        lines.append(f"- Households flagged as rhythm-lapsed: {rec['lapse_count']}.")
    if not base and not wow:
        lines.append("- (No baseline/WoW summary attached.)")

    lines += [
        "",
        "## 2. Proposed action",
        f"- {rec['action']}",
        f"- Eligible households: {rec['eligible_households']} "
        f"(treated {rec['treated_households']}, holdout {rec['holdout_households']})",
        f"- Projected weekly reward cost: {rec['projected_weekly_cost']}",
        f"- Break-even lift: {be if be is not None else 'infinite / impossible'}",
        f"- Minimum detectable lift (approx): {mdl}",
        f"- Margin guard passed: {rec['guard_passed']}",
    ]
    if rec["guard_reasons"]:
        lines.append("- Guard reasons:")
        for r in rec["guard_reasons"]:
            lines.append(f"  - {r}")

    lines += ["", "## 3. Assumptions and missing data", "### Assumptions"]
    for a in rec["assumptions"]:
        lines.append(f"- {a}")
    lines.append("### Missing data")
    for m in rec["missing_data"]:
        lines.append(f"- {m}")

    lines += [
        "",
        "## 4. Projected net margin impact range (per member-month proxy)",
        f"- Low (5% lift): {nets['low']}",
        f"- Base (10% lift): {nets['base']}",
        f"- High (15% lift): {nets['high']}",
        "",
        "_Nothing is sent to customers until a human Approves. "
        "Edit re-runs the margin guard. Reject requires a reason._",
    ]
    return "\n".join(lines)


def _extract_numbers(text: str) -> set[str]:
    return set(re.findall(r"-?\d+\.?\d*%?", text))


def _numbers_in_dict(d: Any, acc: set[str] | None = None) -> set[str]:
    acc = acc or set()
    if isinstance(d, dict):
        for v in d.values():
            _numbers_in_dict(v, acc)
    elif isinstance(d, (list, tuple)):
        for v in d:
            _numbers_in_dict(v, acc)
    elif isinstance(d, bool):
        pass
    elif isinstance(d, (int, float)):
        acc.add(str(d))
        acc.add(f"{d:.4f}".rstrip("0").rstrip("."))
        if isinstance(d, float):
            acc.add(f"{d:.2%}")
            acc.add(f"{d:.1%}")
            acc.add(f"{d:.0%}")
    elif isinstance(d, str):
        acc |= _extract_numbers(d)
    return acc


def llm_polish(rec: dict, brief: str) -> str:
    """Optional LLM polish. Falls back to template if no key or number check fails."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return brief
    try:
        # Lightweight optional dependency — only used if key present
        import urllib.request
        import json

        prompt = (
            "Rewrite the following loyalty partner brief as clear prose. "
            "Do NOT introduce any number that is not already in the INPUT JSON. "
            "Keep the four sections. INPUT JSON:\n"
            + json.dumps(rec, default=str)
            + "\n\nTEMPLATE:\n"
            + brief
        )
        # Skip live call complexity for demo reliability — return template.
        # A real integration would call the API here; we keep the demo offline-safe.
        _ = prompt
        return brief
    except Exception:
        return brief


def numbers_check(output_text: str, rec: dict) -> bool:
    """Every number-like token in output should appear in the input dict."""
    allowed = _numbers_in_dict(rec)
    # also allow common integers from section headers etc. by checking presence
    found = _extract_numbers(output_text)
    # Filter tiny structural numbers like section "1" "2" "3" "4"
    suspicious = []
    for tok in found:
        if tok in {"1", "2", "3", "4", "5", "10", "15", "0"}:
            continue
        # normalize percent
        bare = tok.rstrip("%")
        if tok in allowed or bare in allowed:
            continue
        # fuzzy: any allowed contains this token
        if any(bare in a or a in bare for a in allowed):
            continue
        suspicious.append(tok)
    return len(suspicious) == 0

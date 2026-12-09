"""Break-even lift calculator for margin-safe loyalty rewards.

Key insight: the reward is paid on ALL spend, including incremental spend.
With lift L:

    extra_margin = m * S * L
    reward_cost  = r * (1 - b) * S * (1 + L)
    net          = extra_margin - reward_cost - c
    break-even L = (r*(1-b)*S + c) / (m*S - r*(1-b)*S)

Supplier-funded share reduces the effective reward rate borne by the store.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from intelligence import config


@dataclass
class BreakEvenResult:
    baseline_spend: float
    margin: float
    reward_rate: float
    breakage: float
    fixed_cost: float
    supplier_funded_share: float
    effective_reward_rate: float
    lift: float
    extra_margin: float
    reward_cost: float
    program_cost: float
    net: float
    break_even_lift: float
    impossible: bool
    message: str


def _validate_inputs(
    S: float, m: float, r: float, b: float, c: float, supplier_funded_share: float
) -> None:
    if S <= 0:
        raise ValueError("baseline spend S must be > 0")
    if not (0 < m < 1):
        raise ValueError("gross margin m must be in (0, 1)")
    if not (0 <= r < 1):
        raise ValueError("reward rate r must be in [0, 1)")
    if not (0 <= b <= 1):
        raise ValueError("breakage b must be in [0, 1]")
    if c < 0:
        raise ValueError("fixed cost c must be >= 0")
    if not (0 <= supplier_funded_share <= 1):
        raise ValueError("supplier_funded_share must be in [0, 1]")


def effective_reward_rate(r: float, supplier_funded_share: float = 0.0) -> float:
    """Store-borne reward rate after supplier funding."""
    return r * (1.0 - supplier_funded_share)


def break_even_lift(
    S: float,
    m: float,
    r: float,
    b: float = 0.0,
    c: float = 0.0,
    supplier_funded_share: float = 0.0,
) -> float:
    """Return break-even lift L*. Returns +inf if denominator <= 0."""
    _validate_inputs(S, m, r, b, c, supplier_funded_share)
    r_eff = effective_reward_rate(r, supplier_funded_share)
    denom = m * S - r_eff * (1 - b) * S
    if denom <= 0:
        return float("inf")
    numer = r_eff * (1 - b) * S + c
    return numer / denom


def evaluate_lift(
    S: float,
    m: float,
    r: float,
    L: float,
    b: float = 0.0,
    c: float = 0.0,
    supplier_funded_share: float = 0.0,
) -> BreakEvenResult:
    """Evaluate net margin impact at a given lift L."""
    _validate_inputs(S, m, r, b, c, supplier_funded_share)
    if L < -0.99:
        raise ValueError("lift L must be >= -0.99")

    r_eff = effective_reward_rate(r, supplier_funded_share)
    extra_margin = m * S * L
    reward_cost = r_eff * (1 - b) * S * (1 + L)
    program_cost = c
    net = extra_margin - reward_cost - program_cost
    be = break_even_lift(S, m, r, b, c, supplier_funded_share)
    impossible = not np.isfinite(be)

    if impossible:
        msg = (
            "Reward cost at zero lift already meets or exceeds gross margin "
            "(denominator <= 0). No positive lift can pay for this reward rate."
        )
    else:
        msg = f"Break-even lift ≈ {be:.2%}"

    return BreakEvenResult(
        baseline_spend=S,
        margin=m,
        reward_rate=r,
        breakage=b,
        fixed_cost=c,
        supplier_funded_share=supplier_funded_share,
        effective_reward_rate=r_eff,
        lift=L,
        extra_margin=extra_margin,
        reward_cost=reward_cost,
        program_cost=program_cost,
        net=net,
        break_even_lift=be,
        impossible=impossible,
        message=msg,
    )


def sensitivity_table(
    S: float,
    b: float,
    c: float,
    reward_rates: list[float] | None = None,
    margins: list[float] | None = None,
    supplier_funded_share: float = 0.0,
) -> pd.DataFrame:
    """Heatmap-ready table of break-even lift by reward rate × margin."""
    reward_rates = reward_rates or [0.005, 0.01, 0.02, 0.03, 0.05]
    margins = margins or [0.08, 0.12, 0.15, 0.22, 0.28, 0.35]
    records = []
    for m in margins:
        for r in reward_rates:
            be = break_even_lift(S, m, r, b, c, supplier_funded_share)
            records.append(
                {
                    "margin": m,
                    "reward_rate": r,
                    "break_even_lift": be if np.isfinite(be) else np.nan,
                    "impossible": not np.isfinite(be),
                }
            )
    return pd.DataFrame(records)


def department_break_even_table(
    S: float,
    r: float,
    b: float,
    c: float,
    departments: dict[str, float] | None = None,
    supplier_funded_share: float = 0.0,
) -> pd.DataFrame:
    """Department-level break-even using assumed margins."""
    departments = departments or {
        **{k: v for k, v in list(config.DEPARTMENT_MARGINS.items())[:12]},
        "STAPLE_OIL_LIKE": config.LOW_MARGIN_STAPLE_MARGIN,
    }
    rows = []
    for dept, m in departments.items():
        be = break_even_lift(S, m, r, b, c, supplier_funded_share)
        at5 = evaluate_lift(S, m, r, 0.05, b, c, supplier_funded_share)
        at10 = evaluate_lift(S, m, r, 0.10, b, c, supplier_funded_share)
        rows.append(
            {
                "department": dept,
                "assumed_margin": m,
                "reward_rate": r,
                "break_even_lift": be if np.isfinite(be) else np.nan,
                "impossible": not np.isfinite(be),
                "net_at_5pct_lift": at5.net,
                "net_at_10pct_lift": at10.net,
            }
        )
    return pd.DataFrame(rows).sort_values("assumed_margin")


def result_to_dict(result: BreakEvenResult) -> dict:
    return {
        "baseline_spend": result.baseline_spend,
        "margin": result.margin,
        "reward_rate": result.reward_rate,
        "breakage": result.breakage,
        "fixed_cost": result.fixed_cost,
        "supplier_funded_share": result.supplier_funded_share,
        "effective_reward_rate": result.effective_reward_rate,
        "lift": result.lift,
        "extra_margin": result.extra_margin,
        "reward_cost": result.reward_cost,
        "program_cost": result.program_cost,
        "net": result.net,
        "break_even_lift": (
            result.break_even_lift
            if np.isfinite(result.break_even_lift)
            else None
        ),
        "impossible": result.impossible,
        "message": result.message,
    }

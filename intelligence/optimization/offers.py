"""Offer planner, deterministic margin guard, holdout, and power check."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from intelligence import config
from intelligence.optimization.breakeven import break_even_lift, evaluate_lift


@dataclass
class GuardResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"passed": self.passed, "reasons": list(self.reasons)}


@dataclass
class OfferPlan:
    segment: str
    department: str
    reward_rate: float
    margin: float
    eligible_households: int
    holdout_households: int
    treated_households: int
    mean_weekly_spend: float
    expected_weekly_reward_cost: float
    break_even_lift: float
    break_even_impossible: bool
    min_detectable_lift: float
    n_required_5pct: float
    n_required_10pct: float
    guard: GuardResult
    assumptions: list[str]
    missing_data: list[str]
    holdout_path: str | None = None

    def to_dict(self) -> dict:
        return {
            "segment": self.segment,
            "department": self.department,
            "reward_rate": self.reward_rate,
            "margin": self.margin,
            "eligible_households": self.eligible_households,
            "holdout_households": self.holdout_households,
            "treated_households": self.treated_households,
            "mean_weekly_spend": self.mean_weekly_spend,
            "expected_weekly_reward_cost": self.expected_weekly_reward_cost,
            "break_even_lift": (
                None if self.break_even_impossible else self.break_even_lift
            ),
            "break_even_impossible": self.break_even_impossible,
            "min_detectable_lift": self.min_detectable_lift,
            "n_required_5pct": self.n_required_5pct,
            "n_required_10pct": self.n_required_10pct,
            "guard": self.guard.to_dict(),
            "assumptions": list(self.assumptions),
            "missing_data": list(self.missing_data),
            "holdout_path": self.holdout_path,
        }


def department_margin(department: str) -> float:
    dept = str(department).strip().upper()
    if dept in ("GROCERY", "STAPLE", "STAPLE_OIL_LIKE"):
        # allow explicit low-margin staple demo
        if dept in ("STAPLE", "STAPLE_OIL_LIKE"):
            return config.LOW_MARGIN_STAPLE_MARGIN
    return config.DEPARTMENT_MARGINS.get(
        dept, config.DEPARTMENT_MARGINS.get(department, config.DEFAULT_MARGIN)
    )


def margin_guard(
    reward_rate: float,
    margin: float,
    break_even_L: float,
    projected_reward_liability: float,
    segment_size: int,
    weekly_budget: float = config.WEEKLY_REWARD_BUDGET,
    lift_ceiling: float = config.PLAUSIBLE_LIFT_CEILING,
    min_segment: int = config.MIN_SEGMENT_SIZE,
) -> GuardResult:
    """Deterministic rules — runs before any human sees the recommendation."""
    reasons: list[str] = []
    if reward_rate >= margin:
        reasons.append(
            f"Reward rate {reward_rate:.2%} >= department gross margin {margin:.2%}."
        )
    if not np.isfinite(break_even_L):
        reasons.append(
            "Break-even lift is infinite: reward exceeds margin at zero lift."
        )
    elif break_even_L > lift_ceiling:
        reasons.append(
            f"Required break-even lift {break_even_L:.2%} exceeds plausible "
            f"ceiling {lift_ceiling:.2%}."
        )
    if projected_reward_liability > weekly_budget:
        reasons.append(
            f"Projected weekly reward liability {projected_reward_liability:.2f} "
            f"exceeds budget {weekly_budget:.2f}."
        )
    if segment_size < min_segment:
        reasons.append(
            f"Segment size {segment_size} < minimum {min_segment}; route to human review."
        )
    return GuardResult(passed=len(reasons) == 0, reasons=reasons)


def min_detectable_lift(
    n_per_group: int,
    mean_spend: float,
    std_mult: float = config.SPEND_STD_MULT,
    alpha: float = config.POWER_ALPHA,
    power: float = config.POWER_TARGET,
) -> float:
    """Smallest lift detectable at given alpha/power (two-sample z approx)."""
    if n_per_group <= 1 or mean_spend <= 0:
        return float("inf")
    std = std_mult * mean_spend
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_beta = stats.norm.ppf(power)
    se = std * np.sqrt(2 / n_per_group)
    delta = (z_alpha + z_beta) * se
    return float(delta / mean_spend)


def required_n_per_group(
    lift: float,
    mean_spend: float,
    std_mult: float = config.SPEND_STD_MULT,
    alpha: float = config.POWER_ALPHA,
    power: float = config.POWER_TARGET,
) -> float:
    if lift <= 0 or mean_spend <= 0:
        return float("inf")
    std = std_mult * mean_spend
    z_alpha = stats.norm.ppf(1 - alpha / 2)
    z_beta = stats.norm.ppf(power)
    delta = lift * mean_spend
    n = 2 * (std * (z_alpha + z_beta) / delta) ** 2
    return float(n)


def reserve_holdout(
    household_ids: list | pd.Series,
    fraction: float = config.HOLDOUT_FRACTION,
    seed: int = config.HOLDOUT_SEED,
    path: Path | None = None,
) -> tuple[np.ndarray, np.ndarray, Path]:
    """Reserve holdout BEFORE the offer goes out. Fixed seed, saved to file."""
    ids = np.array(sorted(pd.Series(household_ids).unique()))
    rng = np.random.default_rng(seed)
    n_hold = int(round(len(ids) * fraction))
    hold_idx = rng.choice(len(ids), size=n_hold, replace=False)
    holdout = ids[hold_idx]
    treated = np.setdiff1d(ids, holdout, assume_unique=False)
    config.HOLDOUTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = path or (config.HOLDOUTS_DIR / "holdout_households.csv")
    pd.DataFrame({"household_key": holdout, "group": "holdout"}).to_csv(
        out_path, index=False
    )
    return holdout, treated, out_path


def plan_offer(
    rfm: pd.DataFrame,
    sales: pd.DataFrame,
    segment: str,
    department: str,
    reward_rate: float,
    as_of_week: int,
    breakage: float = config.DEFAULT_BREAKAGE,
    fixed_cost: float = 0.0,
    margin: float | None = None,
    weekly_budget: float = config.WEEKLY_REWARD_BUDGET,
    save_holdout: bool = True,
) -> OfferPlan:
    """Build a fully computed offer plan with guard + power stats."""
    m = margin if margin is not None else department_margin(department)
    seg_hh = rfm.loc[rfm["segment"] == segment, "household_key"]
    eligible = int(seg_hh.nunique())

    # mean weekly spend of segment in trailing weeks up to as_of_week
    hist = sales[
        (sales["week_no"] <= as_of_week)
        & (sales["week_no"] >= as_of_week - 3)
        & (sales["household_key"].isin(seg_hh))
    ]
    if hist.empty:
        mean_weekly = 0.0
    else:
        by_hh_week = hist.groupby(["household_key", "week_no"])["sales_value"].sum()
        mean_weekly = float(by_hh_week.mean()) if len(by_hh_week) else 0.0

    holdout = np.array([])
    treated = seg_hh.to_numpy()
    holdout_path = None
    if eligible > 0 and save_holdout:
        holdout, treated, path = reserve_holdout(seg_hh)
        holdout_path = str(path)

    n_hold = int(len(holdout))
    n_treated = int(len(treated))
    # expected weekly reward cost on treated (paid on expected spend, breakage-adjusted)
    expected_cost = reward_rate * (1 - breakage) * mean_weekly * n_treated

    # monthly-scale break-even using 4 × weekly as proxy for S
    S = mean_weekly * 4 if mean_weekly > 0 else config.DEFAULT_BASELINE_MONTHLY_SPEND
    be = break_even_lift(S, m, reward_rate, breakage, fixed_cost)
    impossible = not np.isfinite(be)

    n_for_power = max(n_treated, 1)
    mdl = min_detectable_lift(n_for_power, mean_weekly if mean_weekly > 0 else 1.0)
    n5 = required_n_per_group(0.05, mean_weekly if mean_weekly > 0 else 1.0)
    n10 = required_n_per_group(0.10, mean_weekly if mean_weekly > 0 else 1.0)

    guard = margin_guard(
        reward_rate=reward_rate,
        margin=m,
        break_even_L=be,
        projected_reward_liability=expected_cost,
        segment_size=eligible,
        weekly_budget=weekly_budget,
    )

    assumptions = [
        f"Assumed department gross margin = {m:.0%} (illustrative, not real).",
        f"Breakage (never redeemed) = {breakage:.0%}.",
        f"Mean weekly spend estimated from trailing up to 4 weeks ending week {as_of_week}.",
        f"Spend std assumed = {config.SPEND_STD_MULT}x mean for power calculations.",
        f"Holdout fraction = {config.HOLDOUT_FRACTION:.0%} reserved before offer goes out.",
        "Reward is paid on ALL spend including incremental spend.",
    ]
    missing = [
        "Real partner gross margins not available — using assumed values.",
        "No store POS totals — cannot compute identified-sales share.",
        "No randomised historical offers — cannot claim causal uplift from this data.",
        "Currency and market are not Ethiopian; demo uses public US retail panel data.",
    ]
    if np.isfinite(mdl) and mdl > config.PLAUSIBLE_LIFT_CEILING:
        missing.append(
            f"Segment too small to detect a plausible lift: min detectable lift "
            f"~{mdl:.0%} with n={n_for_power} per group "
            f"(need ~{n5:.0f} for 5% and ~{n10:.0f} for 10%)."
        )

    return OfferPlan(
        segment=segment,
        department=department,
        reward_rate=reward_rate,
        margin=m,
        eligible_households=eligible,
        holdout_households=n_hold,
        treated_households=n_treated,
        mean_weekly_spend=mean_weekly,
        expected_weekly_reward_cost=expected_cost,
        break_even_lift=be if not impossible else float("inf"),
        break_even_impossible=impossible,
        min_detectable_lift=mdl,
        n_required_5pct=n5,
        n_required_10pct=n10,
        guard=guard,
        assumptions=assumptions,
        missing_data=missing,
        holdout_path=holdout_path,
    )


# Sanity targets from the plan: ~14,400 and ~3,600 when std = 1.5 × mean
def power_sanity_numbers(mean_spend: float = 100.0) -> dict:
    return {
        "n_for_5pct_lift": required_n_per_group(0.05, mean_spend),
        "n_for_10pct_lift": required_n_per_group(0.10, mean_spend),
    }

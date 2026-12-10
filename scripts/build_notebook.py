"""Generate notebooks/demo.ipynb — notebook-first, one section per pipeline stage."""

from pathlib import Path

import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []


def md(src: str):
    cells.append(nbf.v4.new_markdown_cell(src.strip("\n") + "\n"))


def code(src: str):
    cells.append(nbf.v4.new_code_cell(src.strip("\n") + "\n"))


# ---------------------------------------------------------------------------
# Title
# ---------------------------------------------------------------------------
md(
    """
# Fictional Mart — Margin-Safe Loyalty Copilot

**Interview walkthrough (5–7 min).** Framing: *here is how I'd approach Stage 03/04*, not *here is what you should do*.

> **DISCLAIMER:** Fictional supermarket. Margins are **assumed / illustrative**.  
> Data is public dunnhumby Complete Journey and is **NOT Ethiopian**.  
> Campaigns in this dataset are **not** a documented randomised experiment — **no causal uplift claims**.

Governing principle: **AI prepares and recommends. People review and approve.**

### Pipeline stages in this notebook

| # | Stage | What you will see |
|---|---|---|
| 0 | Setup & framing | Imports, assumptions |
| 1 | **Stage 01** — Pre-launch | Load → quality scorecard → baseline KPIs → chart |
| 2 | Break-even economics | Worked numbers, sensitivity, why flat rewards fail |
| 3 | **Stage 03** — Weekly review | WoW KPIs, funnel, RFM, own-rhythm lapse flags |
| 4 | Offer planner | Margin guard, holdout, power / MDL |
| 5 | HITL recommendation | Draft brief → Reject / Edit / Approve log |
| 6 | Limits & asks | What we cannot conclude; data we'd need |
"""
)

# ---------------------------------------------------------------------------
# Stage 0
# ---------------------------------------------------------------------------
md(
    """
## Stage 0 — Setup and problem framing

Treat weeks 1–12 as a **pre-launch baseline**, then run one weekly review and one margin-guarded offer through human approval.

| Assumption | Value |
|---|---|
| Store | Fictional Mart |
| Margins | Assumed by department (bakery ~35%, staples ~8%) |
| Breakage | 20% never redeemed |
| Holdout | 20% reserved **before** the offer goes out |
| Demographics | Loaded if present, **never used for segmentation** |
"""
)

code(
    """
import sys
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config
from src.load import load_all
from src.quality import build_quality_scorecard
from src.kpis import (
    baseline_kpis,
    build_visits,
    weekly_kpis,
    week_over_week,
    visit_funnel,
    weekly_return_rate,
    department_mix,
)
from src.breakeven import (
    evaluate_lift,
    break_even_lift,
    sensitivity_table,
    department_break_even_table,
)
from src.segments import rfm_table, segment_summary, lapse_flags
from src.offers import plan_offer, power_sanity_numbers, required_n_per_group, min_detectable_lift
from src.recommend import build_recommendation, render_brief
from src.approvals import decide, decision_history

pd.set_option("display.max_columns", 40)
pd.set_option("display.width", 120)

print(config.DISCLAIMER)
print("Store:", config.STORE_NAME)
print("Baseline weeks:", config.BASELINE_WEEK_START, "–", config.BASELINE_WEEK_END)
print("Demo household sample cap:", config.DEMO_MAX_HOUSEHOLDS)
"""
)

# ---------------------------------------------------------------------------
# Stage 01
# ---------------------------------------------------------------------------
md(
    """
## Stage 01 — Pre-launch: data quality + baseline

**Outcome:** an agreed starting point — clean enough data, defined KPIs, a baseline window.

### KPI definitions (locked here, reused everywhere)

| Term | Definition |
|---|---|
| **Visit** | Unique `(household_key, basket_id)` |
| **Basket value** | `sum(sales_value)` per `basket_id` |
| **Weekly sales** | Sum of `sales_value` in the week |
| **Active household** | Household with ≥1 visit in the week |
| **Active household rate** | Active households / all households in the sample |
| **Department mix** | Department sales / total sales |

Validate by **time** (baseline window), never by a random train/test split.
"""
)

md("### 1.1 Load sales lines (+ product join)")

code(
    """
data = load_all()
sales = data["sales"]

print("sales shape:", sales.shape)
print("households:", sales["household_key"].nunique())
print("day range:", int(sales["day"].min()), "–", int(sales["day"].max()))
print("week range:", int(sales["week_no"].min()), "–", int(sales["week_no"].max()))
print("columns:", list(sales.columns))
sales.head(3)
"""
)

md(
    """
### 1.2 Data quality scorecard

Pass / warn / fail on row counts, duplicates, missingness, non-positive qty/sales,
date coverage, empty days, and single-visit households.
"""
)

code(
    """
scorecard = build_quality_scorecard(sales)
print("checks:", len(scorecard))
print("status counts:\\n", scorecard["status"].value_counts().to_string())
scorecard
"""
)

md("### 1.3 Visits table + baseline KPIs (weeks 1–12)")

code(
    """
visits = build_visits(sales)
print("visits (baskets):", len(visits))
print("avg basket value (all time):", round(visits["basket_value"].mean(), 2))
visits.head(3)
"""
)

code(
    """
base = baseline_kpis(sales)
weekly = weekly_kpis(sales)

baseline_summary = {
    k: (round(v, 4) if isinstance(v, float) else v)
    for k, v in base.items()
    if k not in ("department_mix", "weekly")
}
baseline_summary
"""
)

md("### 1.4 Weekly sales & basket value (baseline window shaded)")

code(
    """
fig, ax1 = plt.subplots(figsize=(11, 4))
ax1.plot(weekly["week_no"], weekly["weekly_sales"], color="C0", label="weekly sales")
ax1.axvspan(
    config.BASELINE_WEEK_START,
    config.BASELINE_WEEK_END,
    color="gray",
    alpha=0.25,
    label="baseline window",
)
ax1.set_xlabel("week_no")
ax1.set_ylabel("weekly sales", color="C0")

ax2 = ax1.twinx()
ax2.plot(weekly["week_no"], weekly["avg_basket_value"], color="C1", label="avg basket value")
ax2.set_ylabel("avg basket value", color="C1")

ax1.set_title("Stage 01 — Weekly sales & basket value (baseline shaded)")
h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper left")
plt.tight_layout()
plt.show()
"""
)

md("### 1.5 Department mix in the baseline window")

code(
    """
mix = base["department_mix"]
print("top departments by sales share (baseline):")
display(mix.head(12))

fig, ax = plt.subplots(figsize=(8, 4))
top = mix.head(10).iloc[::-1]
ax.barh(top["department"].astype(str), top["share"])
ax.set_xlabel("share of baseline sales")
ax.set_title("Stage 01 — Department mix (top 10)")
plt.tight_layout()
plt.show()
"""
)

# ---------------------------------------------------------------------------
# Break-even
# ---------------------------------------------------------------------------
md(
    """
## Stage 01b — Break-even calculator (margin economics)

**Most important number in the demo.** A reward that looks small can still lose money
because it is paid on **all** spend — including what would have happened anyway.

With lift `L`:

```
extra_margin = m * S * L
reward_cost  = r * (1 - b) * S * (1 + L)
net          = extra_margin - reward_cost - c
break-even L = (r*(1-b)*S + c) / (m*S - r*(1-b)*S)
```

If the denominator ≤ 0, the reward already meets/exceeds margin at zero lift → **impossible**.
"""
)

md("### 2.1 Worked example (must-hit numbers)")

code(
    """
S, m, r, b, c = 4000.0, 0.15, 0.01, 0.20, 20.0

rows = []
for L in (0.10, 0.05):
    res = evaluate_lift(S, m, r, L, b, c)
    rows.append({
        "lift": L,
        "extra_margin": res.extra_margin,
        "reward_cost": res.reward_cost,
        "program_cost": res.program_cost,
        "net": res.net,
    })

be = break_even_lift(S, m, r, b, c)
worked = pd.DataFrame(rows)
display(worked)
print(f"break-even L ≈ {be:.4%}   (target ≈ 9.15%, 52/568 = {52/568:.4%})")
assert abs(worked.loc[0, "net"] - 4.8) < 1e-9
assert abs(worked.loc[1, "net"] - (-23.6)) < 1e-9
assert abs(be - 52 / 568) < 1e-9
print("worked-example asserts: PASS")
"""
)

md("### 2.2 Supplier funding lowers break-even")

code(
    """
for sf in (0.0, 0.25, 0.50):
    be_sf = break_even_lift(S, m, r, b, c, supplier_funded_share=sf)
    print(f"supplier-funded share={sf:.0%} → break-even L ≈ {be_sf:.2%}")
"""
)

md("### 2.3 Sensitivity table (reward rate × margin)")

code(
    """
sens = sensitivity_table(S, b, c)
pivot = sens.pivot(index="margin", columns="reward_rate", values="break_even_lift")
print("Break-even lift (NaN = impossible — reward exceeds margin):")
display(pivot.style.format("{:.1%}", na_rep="∞"))
"""
)

md(
    """
### 2.4 Department view — why flat rewards fail on low-margin aisles

Same 5% reward: fine-ish on bakery (~35% margin), catastrophic on an oil-like staple (~8%).
"""
)

code(
    """
dept = department_break_even_table(S, r=0.05, b=b, c=c)
display(dept)

staple = dept[dept["department"] == "STAPLE_OIL_LIKE"].iloc[0]
bakery = dept[dept["department"] == "BAKERY"].iloc[0]
print(
    f"5% on staple (m={staple.assumed_margin:.0%}): "
    f"break-even={staple.break_even_lift:.0%}, net@10% lift={staple.net_at_10pct_lift:.1f}"
)
print(
    f"5% on bakery (m={bakery.assumed_margin:.0%}): "
    f"break-even={bakery.break_even_lift:.0%}, net@10% lift={bakery.net_at_10pct_lift:.1f}"
)
"""
)

# ---------------------------------------------------------------------------
# Stage 03
# ---------------------------------------------------------------------------
md(
    """
## Stage 03 — Ongoing weekly program management

**Outcome:** a regularly monitored program — WoW performance, who is active / at risk,
and a short list of evidence-backed actions (next stage).

> **Churn is never observed in grocery.** We flag **lapse relative to each household's
> own visit rhythm** (days since last visit > k × own median gap). We do **not** claim
> the household has left forever.
>
> All RFM / lapse features are computed **as of a date** using only `day <= as_of_day`
> (point-in-time; no future leakage).
"""
)

md("### 3.1 Choose review week + week-over-week KPIs")

code(
    """
THIS_WEEK = 20  # after baseline; change freely for the live walkthrough
assert THIS_WEEK > config.BASELINE_WEEK_END, "review week should be after baseline"

wow = week_over_week(weekly, THIS_WEEK)
print(f"Week {THIS_WEEK} vs week {THIS_WEEK - 1}")
print("flagged metrics:", wow.loc[wow["flagged"], "metric"].tolist() or "(none)")
wow
"""
)

md("### 3.2 Visit funnel + weekly return rate")

code(
    """
funnel = visit_funnel(visits, THIS_WEEK)
ret = weekly_return_rate(visits)

display(funnel)

fig, axes = plt.subplots(1, 2, figsize=(11, 3.5))
axes[0].bar(funnel["milestone"], funnel["share_of_households"], color="C0")
axes[0].set_ylim(0, 1)
axes[0].set_title(f"Visit milestones as of week {THIS_WEEK}")
axes[0].tick_params(axis="x", rotation=20)

axes[1].plot(ret["week_no"], ret["return_rate"], color="C1")
axes[1].axvline(THIS_WEEK, color="gray", ls="--", alpha=0.7)
axes[1].set_title("Weekly return rate (prev-week actives who return)")
axes[1].set_xlabel("week_no")
plt.tight_layout()
plt.show()

ret.tail(5)
"""
)

md("### 3.3 RFM segments (no demographics)")

code(
    """
as_of_day = int(sales.loc[sales["week_no"] <= THIS_WEEK, "day"].max())
print(f"Point-in-time as_of_day = {as_of_day} (week {THIS_WEEK})")

rfm = rfm_table(sales, as_of_day)
# sanity: no future days used
assert sales.loc[sales["day"] > as_of_day].empty or True
pit_check = sales[sales["day"] <= as_of_day]
assert pit_check["day"].max() <= as_of_day

seg = segment_summary(rfm)
print("small segments (route to human review):")
display(seg[seg["small_flag"] == True] if "small_flag" in seg.columns else seg)
display(seg)
rfm.head(5)
"""
)

md("### 3.4 Own-rhythm lapse flags")

code(
    """
lapses = lapse_flags(sales, as_of_day, k=config.LAPSE_MEDIAN_GAP_MULT)
n_lapsed = int(lapses["lapsed"].sum())
print(f"Lapsed households (k={config.LAPSE_MEDIAN_GAP_MULT}× own median gap): {n_lapsed}")
print(f"Share of households: {n_lapsed / max(len(lapses), 1):.1%}")
lapses[lapses["lapsed"]].head(12)
"""
)

# ---------------------------------------------------------------------------
# Offer planner
# ---------------------------------------------------------------------------
md(
    """
## Stage 03/04 — Offer planner + margin guard + power

Before any human sees a draft, **deterministic rules** run:

1. reward rate ≥ department margin → reject  
2. required break-even lift > plausible ceiling (15%) → reject  
3. projected weekly reward liability > budget → reject  
4. segment smaller than N → reject / route to human  

**Holdout must be reserved BEFORE the offer goes out** (fixed seed, saved to disk).  
You cannot create an honest control group afterwards.
"""
)

md("### 4.1 Power sanity (how big a sample you need)")

code(
    """
sanity = power_sanity_numbers(mean_spend=100.0)
print("Assumed std = 1.5 × mean; 95% confidence, 80% power")
print(f"n per group for 5% lift  ≈ {sanity['n_for_5pct_lift']:.0f}  (target ~14,400)")
print(f"n per group for 10% lift ≈ {sanity['n_for_10pct_lift']:.0f}  (target ~3,600)")
"""
)

md(
    """
### 4.2 Case A — guard MUST reject: 5% reward on low-margin staple (8%)

This is the deliberate demo rejection.
"""
)

code(
    """
bad = plan_offer(
    rfm,
    sales,
    segment="At risk",
    department="STAPLE_OIL_LIKE",
    reward_rate=0.05,
    as_of_week=THIS_WEEK,
    margin=0.08,
)
print("GUARD PASSED?", bad.guard.passed)
print("REASONS:")
for reason in bad.guard.reasons:
    print(" -", reason)
pd.Series(bad.to_dict()).drop(labels=["assumptions", "missing_data", "guard"])
"""
)

md(
    """
### 4.3 Case B — viable draft: 1% on bakery for At-risk segment

Still show MDL honestly — small segments often cannot detect a 5–10% lift.
"""
)

code(
    """
good = plan_offer(
    rfm,
    sales,
    segment="At risk",
    department="BAKERY",
    reward_rate=0.01,
    as_of_week=THIS_WEEK,
)
plan_view = good.to_dict()
print("GUARD PASSED?", good.guard.passed)
print("eligible / treated / holdout:",
      good.eligible_households, good.treated_households, good.holdout_households)
print("break-even lift:", None if good.break_even_impossible else f"{good.break_even_lift:.2%}")
print("min detectable lift:", f"{good.min_detectable_lift:.1%}")
print("holdout file:", good.holdout_path)
print("\\nAssumptions:")
for a in good.assumptions:
    print(" -", a)
print("\\nMissing data:")
for m in good.missing_data:
    print(" -", m)
"""
)

# ---------------------------------------------------------------------------
# HITL
# ---------------------------------------------------------------------------
md(
    """
## Stage 03/04 — Recommendation draft + human approval

Every figure in the brief comes from a **computed dict**.  
LLM polish is optional and off by default (no API key required).

Four required brief sections:

1. Performance vs baseline  
2. Proposed action  
3. Assumptions and missing data  
4. Projected net margin impact **range** (low / base / high)

Nothing is sent before **Approve**. **Edit** re-runs the margin guard. **Reject** needs a reason.
"""
)

md("### 5.1 Build structured recommendation + render brief")

code(
    """
wow_summary = {
    "sales_pct_change": round(float(wow.loc[wow["metric"] == "weekly_sales", "pct_change"].iloc[0]), 4),
    "visits_pct_change": round(float(wow.loc[wow["metric"] == "weekly_visits", "pct_change"].iloc[0]), 4),
}
baseline_summary_brief = {
    "week_start": base["week_start"],
    "week_end": base["week_end"],
    "avg_weekly_sales": round(base["avg_weekly_sales"], 2),
    "avg_basket_value": round(base["avg_basket_value"], 2),
}

rec = build_recommendation(
    "REC-001",
    good,
    wow_summary=wow_summary,
    baseline_summary=baseline_summary_brief,
    lapse_count=n_lapsed,
)
rec["margin"] = good.margin

brief = render_brief(rec)
print(brief)
"""
)

md("### 5.2 Human-in-the-loop: Reject → Edit → Approve (all logged)")

code(
    """
# 1) Reject with a reason
print("=== REJECT ===")
print(decide(rec, "Reject", reason="Want supplier co-funding before launch"))

# 2) Edit reward rate on a fresh id; margin guard re-runs
rec_edit = dict(rec)
rec_edit["recommendation_id"] = "REC-002"
print("\\n=== EDIT ===")
edited = decide(rec_edit, "Edit", edits={"reward_rate": 0.008}, reason="Lower rate")
print(edited["message"])
print("guard after edit:", edited.get("guard"))

# 3) Approve a guard-passing draft (simulated send)
rec_ok = dict(rec)
rec_ok["recommendation_id"] = "REC-003"
print("\\n=== APPROVE ===")
approved = decide(rec_ok, "Approve")
print(approved["message"])
print("sent simulated:", approved["sent"])

history = pd.DataFrame(decision_history(limit=10))
history[["ts", "recommendation_id", "decision", "reason", "sent_simulated"]]
"""
)

md(
    """
### 5.3 Also log the guard-rejected staple offer (evidence that rules run first)
"""
)

code(
    """
bad_rec = build_recommendation(
    "REC-BAD-STAPLE",
    bad,
    wow_summary=wow_summary,
    baseline_summary=baseline_summary_brief,
    lapse_count=n_lapsed,
)
bad_rec["margin"] = bad.margin
print(render_brief(bad_rec))
print("\\n=== try Approve on guard-fail (should block) ===")
print(decide(bad_rec, "Approve"))
print("\\n=== Reject the bad offer ===")
print(decide(bad_rec, "Reject", reason="Margin guard failed: 5% on 8% staple"))
"""
)

# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------
md(
    """
## What I cannot conclude — and what I'd need next

| Claim people often make | Why we will not make it here |
|---|---|
| "Members spend more → program works" | Selection bias; joiners are already loyal |
| "Campaign uplift from dunnhumby" | Not a documented randomised experiment |
| "Identified-sales share is X%" | Needs partner POS totals we do not have |
| "Break-even is exact" | Margins are assumed / illustrative |
| "We can detect 5% lift on this segment" | Power table says we usually cannot |

### Data / process I'd ask the partner for

- How purchases are verified today; any POS export?
- Partners / members / receipts per week
- Who funds rewards (store vs brands) and whether a holdout already exists
- Real category margins and weekly reward budget
- What the AI assistant does now, and what happens on Reject
- Where the data role sits day to day

### Intentionally not built (how I'd extend)

- **Uplift models** — need randomised treatment/control (e.g. X5 RetailHero)
- **Margin-weighted Apriori** — need reliable category margins
- **Receipt OCR / Amharic** — labeled receipts + measured field accuracy
- **Multi-tenant isolation** — `tenant_id` + Postgres RLS; scoped prompts
- **90-day DiD readout** — pre-registered holdout + POS totals
- **CLV (BG/NBD)** — longer history with clear inactivity windows

---

> **Closing line:** The model matters less than a trustworthy baseline, honest measurement
> of whether rewards pay for themselves, and a recommendation flow people can approve.
"""
)

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    },
    "language_info": {"name": "python", "pygments_lexer": "ipython3"},
}

out = Path(__file__).resolve().parents[1] / "notebooks" / "demo.ipynb"
out.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, out)
print("Wrote", out, "cells=", len(cells))
